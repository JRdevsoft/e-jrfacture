from odoo import Command
from datetime import datetime
from unittest.mock import patch
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestEjrfCommerce(TransactionCase):
    def setUp(self):
        super().setUp()
        self.company = self.env.company

    def test_quick_contacts_search_and_company_safety(self):
        partner = self.env["res.partner"].ejrf_create_quick_contact({
            "name": "Cliente QA Commerce",
            "company_type": "company",
            "phone": "8095551234",
            "email": "cliente.qa@example.test",
        })
        self.assertEqual(partner["name"], "Cliente QA Commerce")

        found = self.env["res.partner"].ejrf_search_contacts("8095551234", 10)
        self.assertTrue(any(item["id"] == partner["id"] for item in found))

    def test_product_and_service_are_native_templates(self):
        product = self.env["product.template"].ejrf_create_article({
            "name": "Producto QA",
            "type": "consu",
            "code": "QA-P",
            "price": 2500,
        })
        service = self.env["product.template"].ejrf_create_article({
            "name": "Servicio QA",
            "type": "service",
            "code": "QA-S",
            "price": 500,
        })
        self.assertFalse(product["type"] == "service")
        self.assertEqual(service["type"], "service")
        self.assertEqual(product["price"], 2500)
        self.assertEqual(service["price"], 500)

    def test_quote_uses_sale_models_calculates_and_confirms(self):
        partner = self.env["res.partner"].ejrf_create_quick_contact({
            "name": "Cliente Cotización QA",
        })
        product = self.env["product.template"].ejrf_create_article({
            "name": "Cable QA",
            "type": "consu",
            "price": 500,
        })
        order = self.env["sale.order"].ejrf_create_document({
            "partner_id": partner["id"],
            "quick_sale": False,
            "lines": [{
                "product_id": product["product_id"],
                "quantity": 2,
                "price": 500,
            }],
        })
        record = self.env["sale.order"].browse(order["id"])
        self.assertEqual(record.partner_id.id, partner["id"])
        self.assertEqual(record.order_line.product_id.id, product["product_id"])
        self.assertEqual(record.amount_untaxed, 1000)

        confirmed = self.env["sale.order"].ejrf_confirm(order["id"])
        record.invalidate_recordset()
        self.assertEqual(record.state, "sale")
        self.assertEqual(confirmed["state"], "sale")

    def test_quick_sale_creates_single_consumer_final_contact(self):
        product = self.env["product.template"].ejrf_create_article({
            "name": "Venta rápida QA",
            "type": "service",
            "price": 100,
        })
        first = self.env["sale.order"].ejrf_create_document({
            "quick_sale": True,
            "lines": [{"product_id": product["product_id"], "quantity": 1, "price": 100}],
        })
        second = self.env["sale.order"].ejrf_create_document({
            "quick_sale": True,
            "lines": [{"product_id": product["product_id"], "quantity": 1, "price": 100}],
        })
        first_record = self.env["sale.order"].browse(first["id"])
        second_record = self.env["sale.order"].browse(second["id"])
        self.assertEqual(first_record.partner_id.id, second_record.partner_id.id)
        self.assertEqual(first_record.partner_id.name, "Consumidor final")

    def test_regular_user_cannot_create_or_confirm_without_sale_permission(self):
        regular = self.env["res.users"].with_context(no_reset_password=True).create({
            "name": "Usuario comercio sin permisos",
            "login": "ejrf-commerce-no-permission",
            "company_id": self.company.id,
            "company_ids": [Command.set([self.company.id])],
            "group_ids": [Command.set([self.env.ref("base.group_user").id])],
        })
        with self.assertRaises(AccessError):
            self.env["sale.order"].with_user(regular).ejrf_create_document({
                "quick_sale": True,
                "lines": [],
            })

    def test_normalized_roles_do_not_grant_system_privilege(self):
        role_ids = (
            self.env.ref("ejrf_commerce.group_ejrf_sales").id,
            self.env.ref("ejrf_commerce.group_ejrf_billing").id,
            self.env.ref("ejrf_commerce.group_ejrf_consulta").id,
        )
        for index, role_id in enumerate(role_ids):
            user = self.env["res.users"].with_context(no_reset_password=True).create({
                "name": "Usuario rol QA %s" % index,
                "login": "ejrf-role-qa-%s" % index,
                "company_id": self.company.id,
                "company_ids": [Command.set([self.company.id])],
                "group_ids": [Command.set([role_id])],
            })
            self.assertFalse(user.has_group("base.group_system"))
            self.assertFalse(user.has_group("base.group_erp_manager"))

    def test_missing_client_or_line_is_human_validation(self):
        with self.assertRaises(ValidationError):
            self.env["sale.order"].ejrf_create_document({
                "quick_sale": False,
                "lines": [],
            })

    def test_partner_from_another_company_is_rejected(self):
        other_company = self.env["res.company"].create({"name": "Otra compañía QA"})
        other_partner = self.env["res.partner"].with_company(other_company).create({
            "name": "Cliente otra compañía",
            "is_company": True,
            "company_id": other_company.id,
        })
        product = self.env["product.template"].ejrf_create_article({
            "name": "Artículo multiempresa QA",
            "type": "consu",
            "price": 100,
        })
        with self.assertRaises(ValidationError):
            self.env["sale.order"].ejrf_create_document({
                "partner_id": other_partner.id,
                "quick_sale": False,
                "lines": [{"product_id": product["product_id"], "quantity": 1, "price": 100}],
            })

    def test_sale_invoice_partial_and_full_payment(self):
        partner = self.env["res.partner"].ejrf_create_quick_contact({
            "name": "Cliente factura QA",
        })
        product = self.env["product.template"].ejrf_create_article({
            "name": "Servicio facturable QA",
            "type": "service",
            "price": 1000,
        })
        order = self.env["sale.order"].ejrf_create_document({
            "partner_id": partner["id"],
            "quick_sale": False,
            "lines": [{"product_id": product["product_id"], "quantity": 1, "price": 1000}],
        })
        confirmed = self.env["sale.order"].ejrf_confirm(order["id"])
        invoice = self.env["sale.order"].ejrf_invoice_sale(order["id"])
        move = self.env["account.move"].browse(invoice["id"])
        self.assertEqual(move.state, "posted")
        self.assertEqual(move.move_type, "out_invoice")
        self.assertEqual(move.company_id.id, self.company.id)
        self.assertEqual(move.amount_total, confirmed["total"])

        journal = self.env["account.journal"].search([
            ("company_id", "=", self.company.id),
            ("type", "=", "cash"),
            ("active", "=", True),
        ], limit=1)
        if not journal:
            journal = self.env["account.journal"].create({
                "name": "Caja QA Mandato 03",
                "type": "cash",
                "code": "QAC03",
                "company_id": self.company.id,
            })
        partial = self.env["account.move"].ejrf_register_payment(invoice["id"], 400, journal.id)
        self.assertEqual(partial["payment_state"], "partial")
        self.assertEqual(partial["paid"], 400)
        self.assertAlmostEqual(partial["pending"], move.amount_residual_signed)

        paid = self.env["account.move"].ejrf_register_payment(invoice["id"], partial["pending"], journal.id)
        self.assertEqual(paid["payment_state"], "paid")
        self.assertEqual(paid["pending"], 0)
        self.assertGreaterEqual(self.env["sale.order"].ejrf_dashboard()["collections_today"], 400)

    def test_receivables_filter_and_partner_balance(self):
        partner = self.env["res.partner"].ejrf_create_quick_contact({
            "name": "Cliente por cobrar QA",
        })
        product = self.env["product.template"].ejrf_create_article({
            "name": "Producto por cobrar QA",
            "type": "consu",
            "price": 750,
        })
        order = self.env["sale.order"].ejrf_create_document({
            "partner_id": partner["id"],
            "quick_sale": False,
            "lines": [{"product_id": product["product_id"], "quantity": 1, "price": 750}],
        })
        self.env["sale.order"].ejrf_confirm(order["id"])
        invoice = self.env["sale.order"].ejrf_invoice_sale(order["id"])
        receivables = self.env["account.move"].ejrf_receivables("pending")
        self.assertTrue(any(item["id"] == invoice["id"] for item in receivables))

        balance = self.env["res.partner"].ejrf_partner_balance(partner["id"])
        self.assertGreaterEqual(balance["open_count"], 1)
        self.assertGreater(balance["open_total"], 0)

    def test_saved_quotation_can_be_reopened_adjusted_without_duplication(self):
        partner = self.env["res.partner"].ejrf_create_quick_contact({"name": "Cliente edición QA"})
        product = self.env["product.template"].ejrf_create_article({"name": "Servicio edición QA", "type": "service", "price": 100})
        values = {"partner_id": partner["id"], "lines": [{"product_id": product["product_id"], "quantity": 1, "price": 100}]}
        order = self.env["sale.order"].ejrf_create_document(values)
        values["order_id"] = order["id"]
        values["lines"][0]["quantity"] = 3
        adjusted = self.env["sale.order"].ejrf_create_document(values)
        self.assertEqual(adjusted["id"], order["id"])
        self.assertEqual(adjusted["subtotal"], 300)
        self.assertEqual(len(adjusted["lines"]), 1)
        record = self.env["sale.order"].browse(order["id"])
        record.order_line.discount = 10
        line_id = record.order_line.id
        values["lines"] = self.env["sale.order"].ejrf_order_detail(order["id"])["lines"]
        adjusted = self.env["sale.order"].ejrf_create_document(values)
        self.assertEqual(adjusted["subtotal"], 270)
        self.assertEqual(record.order_line.id, line_id)
        self.env["sale.order"].ejrf_confirm(order["id"])
        with self.assertRaises(ValidationError):
            self.env["sale.order"].ejrf_create_document(values)

    def test_update_customer_and_reject_nonfinite_quantity(self):
        partner = self.env["res.partner"].ejrf_create_quick_contact({"name": "Cliente editar QA"})
        self.env["res.partner"].ejrf_update_contact(partner["id"], {"name": "Cliente actualizado QA", "phone": "8095550202"})
        self.assertEqual(self.env["res.partner"].browse(partner["id"]).phone, "8095550202")
        product = self.env["product.template"].ejrf_create_article({"name": "Servicio NaN QA", "type": "service"})
        for quantity in (float("nan"), float("inf")):
            with self.assertRaises(ValidationError):
                self.env["sale.order"].ejrf_create_document({"partner_id": partner["id"], "lines": [{"product_id": product["product_id"], "quantity": quantity, "price": 100}]})

    def test_consulta_can_read_sales_but_cannot_mutate_native_contacts(self):
        user = self.env["res.users"].with_context(no_reset_password=True).create({
            "name": "Consulta nativa QA", "login": "ejrf-readonly-native-qa",
            "company_id": self.company.id, "company_ids": [Command.set([self.company.id])],
            "group_ids": [Command.set([self.env.ref("ejrf_commerce.group_ejrf_consulta").id])],
        })
        self.assertIsInstance(self.env["sale.order"].with_user(user).ejrf_recent_documents(), list)
        self.assertIsInstance(self.env["account.move"].with_user(user).ejrf_receivables(), list)
        with self.assertRaises(AccessError), self.env.cr.savepoint():
            self.env["res.partner"].with_user(user).create({"name": "No permitido QA"})

    def test_business_admin_can_onboard_without_system_privileges(self):
        user = self.env["res.users"].with_context(no_reset_password=True).create({
            "name": "Admin negocio perfil QA", "login": "ejrf-business-profile-qa",
            "company_id": self.company.id, "company_ids": [Command.set([self.company.id])],
            "group_ids": [Command.set([self.env.ref("ejrf_commerce.group_ejrf_administrator").id])],
        })
        Company = self.env["res.company"].with_user(user)
        self.assertTrue(Company.ejrf_get_onboarding_state()["can_configure"])
        result = Company.ejrf_save_onboarding({"trade_name": "Negocio administrador QA", "business_type": "services", "capabilities": {}})
        self.assertTrue(result["onboarding_completed"])
        self.assertFalse(user.has_group("base.group_system"))
        self.assertFalse(user.has_group("base.group_erp_manager"))
        product = self.env["product.template"].with_user(user).ejrf_create_article({"name": "Artículo admin negocio QA", "price": 100})
        self.env["product.template"].with_user(user).ejrf_set_article_publication(product["id"], True, "both")
        self.assertTrue(self.env["product.template"].browse(product["id"]).is_published)

    def test_dashboard_today_uses_local_day_and_only_new_web_requests(self):
        Sale = self.env["sale.order"].with_context(tz="America/Santo_Domingo")
        partner = self.env["res.partner"].ejrf_create_quick_contact({"name": "Cliente horario QA"})
        product = self.env["product.template"].ejrf_create_article({"name": "Servicio horario QA", "type": "service", "price": 100})
        with patch("odoo.addons.ejrf_commerce.models.commerce_api.fields.Datetime.now", return_value=datetime(2026, 12, 13, 12)):
            before = Sale.ejrf_dashboard()["sales_today"]
            for date in (datetime(2026, 12, 13, 3, 30), datetime(2026, 12, 13, 4, 30)):
                order = Sale.ejrf_create_document({"partner_id": partner["id"], "lines": [{"product_id": product["product_id"], "quantity": 1, "price": 100}]})
                Sale.ejrf_confirm(order["id"])
                Sale.browse(order["id"]).write({"date_order": date, "ejrf_web_origin": "web_order"})
            self.assertEqual(Sale.ejrf_dashboard()["sales_today"], before + 1)
