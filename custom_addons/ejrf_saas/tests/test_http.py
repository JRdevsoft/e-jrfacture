import json
import re
import secrets
from datetime import timedelta
from unittest.mock import patch

from odoo import Command
from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestSaasHttp(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Access = cls.env["ejrf.saas.access"]
        cls.Access.ejrf_change_access("activate")
        cls.today = cls.Access._today()
        cls.password = "Aa7!" + secrets.token_urlsafe(24)
        cls.portal = cls.env["res.users"].with_context(no_reset_password=True).create({
            "name": "QA SaaS Portal", "login": secrets.token_hex(8) + "@example.test", "password": cls.password,
            "company_id": cls.env.company.id, "company_ids": [Command.set(cls.env.company.ids)],
            "group_ids": [Command.set(cls.env.ref("base.group_portal").ids)],
        })
        cls.portal.partner_id.company_id = cls.env.company
        cls.owner = cls.env["res.users"].browse(cls.env["res.users"].ejrf_provision_owner({
            "name": "QA SaaS HTTP owner", "email": secrets.token_hex(8) + "@example.test", "password": cls.password, "lang": "es_ES",
        })["id"])
        cls.product = cls.env["product.template"].ejrf_create_article({"name": "QA SaaS public service", "type": "service", "price": 100})
        cls.env["product.template"].ejrf_set_article_publication(cls.product["id"], True, "both")
        cls.quote = cls.env["sale.order"].ejrf_create_document({"partner_id": cls.portal.partner_id.id, "lines": [{"product_id": cls.product["product_id"], "quantity": 1, "price": 100}]})
        order = cls.env["sale.order"].ejrf_create_document({"partner_id": cls.portal.partner_id.id, "lines": [{"product_id": cls.product["product_id"], "quantity": 1, "price": 100}]})
        cls.env["sale.order"].ejrf_confirm(order["id"])
        cls.invoice = cls.env["sale.order"].ejrf_invoice_sale(order["id"])

    def url_open(self, *args, **kwargs):
        kwargs.setdefault("timeout", 60)
        return super().url_open(*args, **kwargs)

    def token(self):
        response = self.url_open("/web/login")
        return re.search(r'name="csrf_token"[^>]*value="([^"]+)"', response.text)[1]

    def expire(self):
        self.Access.ejrf_change_access("trial", {"trial_start": str(self.today), "trial_end": str(self.today)})
        with patch.object(type(self.Access), "_today", return_value=self.today + timedelta(days=1)):
            self.Access._cron_expire_trial()

    def public_post(self, kind):
        return self.url_open("/tienda/" + kind, data={"csrf_token": self.token(), "product_id": self.product["id"],
            "name": "QA SaaS visitor", "email": "saas-http-visitor@example.test", "quantity": "1"})

    def test_trial_public_order_and_quote_are_normal_native_documents(self):
        self.Access.ejrf_change_access("trial", {"trial_start": str(self.today), "trial_end": str(self.today + timedelta(days=50))})
        before = self.env["sale.order"].search_count([])
        for kind in ("pedido", "cotizacion"):
            response = self.public_post(kind)
            self.assertEqual(response.status_code, 200)
        self.assertEqual(self.env["sale.order"].search_count([]), before + 2)

    def test_expired_website_is_informative_and_rejects_forged_posts_without_leaks(self):
        self.expire()
        before = {model: self.env[model].search_count([]) for model in ("sale.order", "res.partner")}
        product = self.url_open("/tienda/articulo/%s" % self.product["id"])
        self.assertEqual(product.status_code, 200)
        self.assertIn("QA SaaS public service", product.text)
        self.assertNotIn('action="/tienda/pedido"', product.text)
        for kind in ("pedido", "cotizacion"):
            response = self.public_post(kind)
            self.assertEqual(response.status_code, 200)
            self.assertNotIn("Traceback", response.text)
            self.assertNotIn("RPC_ERROR", response.text)
            self.assertNotIn('class="ejrf_request_form"', response.text)
        self.assertEqual(before, {model: self.env[model].search_count([]) for model in before})

    def test_active_restores_public_operations_after_expiry(self):
        self.expire()
        self.Access.ejrf_change_access("activate")
        before = self.env["sale.order"].search_count([])
        self.assertEqual(self.public_post("cotizacion").status_code, 200)
        self.assertEqual(self.env["sale.order"].search_count([]), before + 1)

    def test_portal_reads_own_quotes_invoices_while_expired_and_cannot_manage_contract(self):
        self.expire()
        self.authenticate(self.portal.login, self.password)
        for path, name in (("/my/orders/%s" % self.quote["id"], self.quote["name"]), ("/my/invoices/%s" % self.invoice["id"], self.invoice["name"])):
            response = self.url_open(path)
            self.assertEqual(response.status_code, 200)
            self.assertIn(name, response.text)
        denied = self.url_open("/web/dataset/call_kw/ejrf.saas.access/ejrf_change_access", data=json.dumps({
            "jsonrpc": "2.0", "id": 1, "params": {"model": "ejrf.saas.access", "method": "ejrf_change_access", "args": ["activate"], "kwargs": {}},
        }), headers={"Content-Type": "application/json"})
        self.assertIn("error", denied.json())
        self.assertEqual(self.url_open("/ejrf/export/invoices").status_code, 403)

    def test_owner_can_login_and_export_but_cannot_create_orders_after_expiry(self):
        self.expire()
        self.authenticate(self.owner.login, self.password)
        for kind in ("customers", "products", "orders", "invoices"):
            response = self.url_open("/ejrf/export/" + kind)
            self.assertEqual(response.status_code, 200)
            self.assertIn("text/csv", response.headers["Content-Type"])
        response = self.url_open("/web/dataset/call_kw/sale.order/ejrf_create_document", data=json.dumps({
            "jsonrpc": "2.0", "id": 1, "params": {"model": "sale.order", "method": "ejrf_create_document", "args": [{"quick_sale": True, "lines": []}], "kwargs": {}},
        }), headers={"Content-Type": "application/json"})
        self.assertIn("error", response.json())
