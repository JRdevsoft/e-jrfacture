import secrets
from datetime import timedelta
from unittest.mock import patch

from odoo import Command
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestSaasLifecycle(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Access = cls.env["ejrf.saas.access"]
        cls.today = cls.Access._today()
        cls.Access.ejrf_change_access("activate")
        cls.customer = cls.env["res.partner"].ejrf_create_quick_contact({"name": "QA SaaS preserved customer"})
        cls.product = cls.env["product.template"].ejrf_create_article({"name": "QA SaaS preserved service", "type": "service", "price": 100})
        cls.order = cls.env["sale.order"].ejrf_create_document({"partner_id": cls.customer["id"], "lines": [{"product_id": cls.product["product_id"], "quantity": 1, "price": 100}]})
        cls.env["sale.order"].ejrf_confirm(cls.order["id"])
        cls.invoice = cls.env["sale.order"].ejrf_invoice_sale(cls.order["id"])
        cls.owner = cls.env["res.users"].browse(cls.env["res.users"].ejrf_provision_owner({
            "name": "QA SaaS business owner", "email": secrets.token_hex(8) + "@example.test", "lang": "es_ES", "password": "Aa7!" + secrets.token_urlsafe(24),
        })["id"])

    def trial(self, days=50):
        return self.Access.ejrf_change_access("trial", {"trial_start": str(self.today), "trial_end": str(self.today + timedelta(days=days))})

    def expire(self):
        self.trial()
        with patch.object(type(self.Access), "_today", return_value=self.today + timedelta(days=51)):
            self.Access._cron_expire_trial()

    def new_quote(self):
        return self.env["sale.order"].ejrf_create_document({"partner_id": self.customer["id"], "lines": [{"product_id": self.product["product_id"], "quantity": 1, "price": 100}]})

    def test_custom_fifty_day_trial_has_exact_date_and_permits_operations(self):
        state = self.trial()
        self.assertEqual(state["status"], "TRIAL")
        self.assertEqual(state["days_remaining"], 50)
        self.assertIn(state["end_display"], state["message"])
        self.assertTrue(self.new_quote()["id"])
        self.assertFalse(state["limited"])

    def test_dates_invalid_missing_reversed_and_past_are_rejected(self):
        for start, end in ((str(self.today), None), ("invalid", str(self.today)), (str(self.today), "2027-02-31"), (str(self.today), str(self.today - timedelta(days=1))), (str(self.today - timedelta(days=3)), str(self.today - timedelta(days=1)))):
            with self.assertRaises(ValidationError):
                self.Access.ejrf_change_access("trial", {"trial_start": start, "trial_end": end})
        with self.assertRaises(ValidationError):
            self.Access.ejrf_change_access("activate", {"trial_end": str(self.today)})

    def test_boundary_end_date_is_inclusive_and_clock_is_not_user_controlled(self):
        self.trial(0)
        self.Access._check_operation()
        self.assertFalse(self.Access._cron_expire_trial())
        state = self.Access.with_context(tz="Pacific/Kiritimati", today="2000-01-01").ejrf_get_access_status()
        self.assertEqual(state["days_remaining"], 0)
        with patch.object(type(self.Access), "_today", return_value=self.today + timedelta(days=1)):
            with self.assertRaises(ValidationError):
                self.new_quote()
            self.assertTrue(self.Access._cron_expire_trial())

    def test_cron_is_idempotent_and_audited_once(self):
        self.trial()
        before = self.env["ejrf.saas.event"].search_count([])
        with patch.object(type(self.Access), "_today", return_value=self.today + timedelta(days=51)):
            self.assertTrue(self.Access._cron_expire_trial())
            self.assertFalse(self.Access._cron_expire_trial())
        self.assertEqual(self.env["ejrf.saas.event"].search_count([]), before + 1)
        self.assertEqual(self.Access._current().status, "TRIAL_EXPIRED")

    def test_expiry_blocks_even_before_cron(self):
        self.trial(2)
        with patch.object(type(self.Access), "_today", return_value=self.today + timedelta(days=3)):
            self.assertEqual(self.Access._current().status, "TRIAL")
            self.assertTrue(self.Access.ejrf_get_access_status()["limited"])
            with self.assertRaises(ValidationError):
                self.new_quote()

    def test_expired_blocks_native_and_sudo_mutations(self):
        self.expire()
        attempts = [
            lambda: self.new_quote(),
            lambda: self.env["sale.order"].sudo().create({"partner_id": self.customer["id"]}),
            lambda: self.env["sale.order"].browse(self.order["id"]).write({"client_order_ref": "blocked"}),
            lambda: self.env["product.template"].sudo().create({"name": "blocked"}),
            lambda: self.env["res.partner"].create({"name": "blocked"}),
            lambda: self.env["account.move"].create({"move_type": "out_invoice", "partner_id": self.customer["id"]}),
            lambda: self.env["account.payment"].create({"amount": 1}),
            lambda: self.env["account.partial.reconcile"].create({}),
            lambda: self.env["account.move"].ejrf_register_payment(self.invoice["id"], 1, 0),
            lambda: self.env["sale.order"].with_context(install_mode=True, skip_saas=True).create({"partner_id": self.customer["id"]}),
        ]
        for attempt in attempts:
            with self.assertRaises(ValidationError):
                attempt()

    def test_existing_data_and_exports_survive_expiry(self):
        order = self.env["sale.order"].browse(self.order["id"])
        invoice = self.env["account.move"].browse(self.invoice["id"])
        before = (order.name, order.state, order.amount_total, invoice.name, invoice.state, invoice.amount_residual, order.partner_id.id)
        counts = {model: self.env[model].search_count([]) for model in ("res.partner", "product.template", "sale.order", "account.move", "account.payment")}
        self.expire()
        self.assertEqual(before, (order.name, order.state, order.amount_total, invoice.name, invoice.state, invoice.amount_residual, order.partner_id.id))
        self.assertEqual(counts, {model: self.env[model].search_count([]) for model in counts})
        self.assertEqual(order.with_user(self.owner).export_data(["name"])["datas"][0][0], order.name)
        order.write({"access_token": secrets.token_hex(16)})

    def test_expired_to_active_restores_quote_sale_invoice_and_data(self):
        self.expire()
        result = self.Access.ejrf_change_access("activate", {"reason": "QA activation"})
        self.assertFalse(result["limited"])
        order = self.new_quote()
        self.env["sale.order"].ejrf_confirm(order["id"])
        self.assertTrue(self.env["sale.order"].ejrf_invoice_sale(order["id"])["id"])
        self.assertTrue(self.env["account.move"].browse(self.invoice["id"]).exists())

    def test_expired_to_extended_trial_restores_operations(self):
        self.expire()
        result = self.Access.ejrf_change_access("extend", {"trial_end": str(self.today + timedelta(days=80)), "reason": "QA extension"})
        self.assertEqual(result["status"], "TRIAL")
        self.assertEqual(result["days_remaining"], 80)
        self.assertTrue(self.new_quote()["id"])

    def test_suspension_and_both_reactivation_modes(self):
        self.Access.ejrf_change_access("suspend", {"reason": "QA pause"})
        self.assertTrue(self.Access._current().suspended_at)
        with self.assertRaises(ValidationError):
            self.new_quote()
        self.Access.ejrf_change_access("activate")
        self.assertTrue(self.new_quote()["id"])
        self.Access.ejrf_change_access("suspend")
        self.Access.ejrf_change_access("resume_trial", {"trial_start": str(self.today), "trial_end": str(self.today + timedelta(days=40))})
        self.assertTrue(self.new_quote()["id"])

    def test_future_start_waits_and_notice_urgency_is_progressive(self):
        self.Access.ejrf_change_access("trial", {"trial_start": str(self.today + timedelta(days=2)), "trial_end": str(self.today + timedelta(days=40))})
        self.assertTrue(self.Access.ejrf_get_access_status()["limited"])
        for remaining, level in ((10, "info"), (7, "warning"), (3, "warning"), (1, "urgent"), (0, "urgent")):
            state = self.trial(remaining)
            self.assertEqual(state["level"], level)
            self.assertIn(state["end_display"], state["message"])

    def test_owner_employees_and_portal_cannot_change_access(self):
        for group in ("ejrf_commerce.group_ejrf_administrator", "ejrf_commerce.group_ejrf_sales", "base.group_portal"):
            user = self.env["res.users"].with_context(no_reset_password=True).create({"name": "QA SaaS forbidden", "login": secrets.token_hex(10),
                "company_id": self.env.company.id, "company_ids": [Command.set(self.env.company.ids)], "group_ids": [Command.set(self.env.ref(group).ids)]})
            for action in ("trial", "activate", "suspend", "extend"):
                with self.assertRaises(AccessError):
                    self.Access.with_user(user).ejrf_change_access(action, {})
            with self.assertRaises(AccessError):
                self.Access.with_user(user).ejrf_run_expiry_scheduler()

    def test_direct_writes_context_forgery_and_audit_tampering_are_denied(self):
        for context in ({}, {"_ejrf_saas_internal": True}, {"_ejrf_saas_internal": {"allowed": True}}):
            with self.assertRaises(AccessError):
                self.Access._current().with_context(**context).write({"status": "ACTIVE"})
        self.trial()
        event = self.env["ejrf.saas.event"].search([], order="id desc", limit=1)
        self.assertEqual(event.actor_id, self.env.user)
        self.assertEqual(event.tenant, self.env.cr.dbname)
        self.assertEqual(event.new_status, "TRIAL")
        self.assertEqual(event.new_end, self.today + timedelta(days=50))
        with self.assertRaises(AccessError):
            event.write({"reason": "tampered"})
        with self.assertRaises(AccessError):
            event.unlink()
        with self.assertRaises(AccessError):
            self.Access._current().unlink()

    def test_account_preferences_remain_available_without_self_extension(self):
        self.expire()
        self.owner.with_user(self.owner).write({"lang": "en_US"})
        self.owner.partner_id.with_user(self.owner).write({"phone": "18099028301"})
        self.assertEqual(self.owner.lang, "en_US")
        with self.assertRaises(AccessError):
            self.Access.with_user(self.owner).ejrf_change_access("extend", {"trial_end": "2099-01-01"})

    def test_one_contract_applies_to_all_companies_without_tenant_fields(self):
        self.assertEqual(self.Access.sudo().search_count([]), 1)
        second_company = self.env["res.company"].create({"name": "QA second company same tenant"})
        shared = self.env["res.partner"].create({"name": "QA shared contact", "company_id": False})
        second_order = self.env["sale.order"].with_company(second_company).create({"partner_id": shared.id, "company_id": second_company.id})
        self.assertTrue(second_order.id)
        self.expire()
        with self.assertRaises(ValidationError):
            second_order.write({"client_order_ref": "blocked"})
        self.assertEqual(self.Access.with_company(second_company)._current().id, self.Access._current().id)
        self.assertNotIn("tenant_id", self.env["sale.order"]._fields)

    def test_qa_backdate_tool_is_unavailable_in_development_database(self):
        with self.assertRaises(AccessError):
            self.Access.ejrf_qa_backdate_trial(str(self.today - timedelta(days=1)))
