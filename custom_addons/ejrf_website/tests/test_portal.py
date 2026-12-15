import json
import re
import secrets

from odoo import Command
from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestEjrfPortalIsolation(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.password = secrets.token_urlsafe(24)
        cls.portal = cls.env["res.users"].with_context(no_reset_password=True).create({
            "name": "Portal propio QA M08", "login": "portal-m08@example.test", "password": cls.password,
            "company_id": cls.env.company.id, "company_ids": [Command.set([cls.env.company.id])],
            "group_ids": [Command.set([cls.env.ref("base.group_portal").id])],
        })
        other = cls.env["res.partner"].create({"name": "Cliente ajeno portal QA M08", "company_id": cls.env.company.id})
        product = cls.env["product.template"].ejrf_create_article({"name": "Servicio portal QA M08", "type": "service", "price": 100})
        cls.orders = []
        cls.invoices = []
        for partner in (cls.portal.partner_id, other):
            order = cls.env["sale.order"].ejrf_create_document({"partner_id": partner.id, "lines": [{"product_id": product["product_id"], "quantity": 1, "price": 100}]})
            cls.env["sale.order"].ejrf_confirm(order["id"])
            invoice = cls.env["sale.order"].ejrf_invoice_sale(order["id"])
            cls.orders.append(order)
            cls.invoices.append(invoice)

    def test_portal_owns_orders_and_invoices_and_denies_changed_ids(self):
        self.authenticate(self.portal.login, self.password)
        for route, documents in (("orders", self.orders), ("invoices", self.invoices)):
            own = self.url_open("/my/%s/%s" % (route, documents[0]["id"]))
            self.assertEqual(own.status_code, 200)
            self.assertIn(documents[0]["name"], own.text)
            other = self.url_open("/my/%s/%s" % (route, documents[1]["id"]))
            self.assertNotIn(documents[1]["name"], other.text)
        # The private application and team tools stay inaccessible to Portal.
        private = self.url_open("/odoo/action-ejrf_ui.action_ejrf_home")
        self.assertIn('/my', private.url)
        denied = self.url_open("/web/dataset/call_kw/res.users/ejrf_team", data=json.dumps({
            "jsonrpc": "2.0", "id": 1, "params": {"model": "res.users", "method": "ejrf_team", "args": [], "kwargs": {}},
        }), headers={"Content-Type": "application/json"})
        self.assertIn("error", denied.json())
        token = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', self.url_open("/my").text)[1]
        logged_out = self.url_open("/web/session/logout", data={"csrf_token": token})
        self.assertIn("/ejrfacture", logged_out.url)
        self.authenticate(self.portal.login, self.password)
        self.assertIn(self.orders[0]["name"], self.url_open("/my/orders/%s" % self.orders[0]["id"]).text)

    def test_public_request_csrf_and_invalid_id_do_not_raise_server_error(self):
        invalid = self.url_open("/tienda/cotizacion?product_id=invalid")
        self.assertEqual(invalid.status_code, 200)
        denied = self.url_open("/tienda/pedido", data={"product_id": "1", "name": "Sin CSRF"})
        self.assertEqual(denied.status_code, 400)
