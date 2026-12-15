from odoo import Command
from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestEjrfPublicStorefront(TransactionCase):
    def test_operator_provisions_minimal_owner_without_system_privileges(self):
        import secrets
        result = self.env["website"].with_user(self.env.ref("base.user_admin")).ejrf_provision_business({
            "business_name": "Negocio QA provisioning 08.1", "owner_name": "Propietario QA provisioning",
            "owner_email": secrets.token_hex(8) + "@example.test", "phone": "", "lang": "es_ES",
            "owner_password": "Aa7!" + secrets.token_urlsafe(24),
            "operator_login": secrets.token_hex(8) + "@example.test", "operator_password": secrets.token_urlsafe(36),
        })
        owner = self.env["res.users"].browse(result["owner_id"])
        self.assertTrue(owner.has_group("ejrf_commerce.group_ejrf_administrator"))
        self.assertFalse(owner.has_group("base.group_system"))
        self.assertFalse(owner.has_group("base.group_erp_manager"))
        self.assertFalse(self.env.company.ejrf_onboarding_completed)
        self.assertEqual(self.website.homepage_url, "/negocio")
        from odoo.exceptions import AccessError
        with self.assertRaises(AccessError):
            self.env["website"].with_user(owner).ejrf_provision_business({})

    def setUp(self):
        super().setUp()
        self.company = self.env.company
        self.website = self.env["website"].search([
            ("company_id", "=", self.company.id),
        ], limit=1)
        if not self.website:
            self.website = self.env["website"].create({
                "name": "QA e-JRfacture",
                "company_id": self.company.id,
            })

    def _product(self, published=True, name="Artículo QA web"):
        product = self.env["product.template"].create({
            "name": name,
            "type": "consu",
            "list_price": 125,
            "sale_ok": True,
            "is_published": published,
            "company_id": self.company.id,
            "website_id": self.website.id,
            "ejrf_web_mode": "both",
            "ejrf_show_web_price": True,
        })
        return product

    def test_public_quote_creates_partner_order_and_origin(self):
        product = self._product()
        result = self.env["sale.order"].with_company(self.company).sudo().ejrf_create_public_request({
            "website_id": self.website.id,
            "origin": "web_quote",
            "name": "Cliente Web QA",
            "company_name": "",
            "phone": "8095550101",
            "whatsapp": "",
            "email": "web.qa@example.test",
            "message": "Necesito una propuesta.",
            "lines": [{"product_id": product.product_variant_id.id, "quantity": 2}],
        })
        order = self.env["sale.order"].browse(result["order_id"])
        self.assertEqual(order.partner_id.email, "web.qa@example.test")
        self.assertEqual(order.ejrf_web_origin, "web_quote")
        self.assertEqual(order.order_line.product_uom_qty, 2)
        self.assertEqual(order.amount_untaxed, 250)

    def test_public_request_reuses_exact_safe_contact(self):
        partner = self.env["res.partner"].create({
            "name": "Contacto existente",
            "email": "existente@example.test",
            "company_id": self.company.id,
        })
        product = self._product(name="Pedido QA")
        result = self.env["sale.order"].with_company(self.company).sudo().ejrf_create_public_request({
            "website_id": self.website.id,
            "origin": "web_order",
            "name": "Otro nombre",
            "phone": "",
            "whatsapp": "",
            "email": "existente@example.test",
            "message": "",
            "lines": [{"product_id": product.product_variant_id.id, "quantity": 1}],
        })
        order = self.env["sale.order"].browse(result["order_id"])
        self.assertEqual(order.partner_id.id, partner.id)
        self.assertEqual(order.ejrf_web_origin, "web_order")
        self.assertEqual(order.state, "draft")

    def test_unpublished_article_is_rejected(self):
        unpublished = self._product(published=False, name="Artículo oculto")
        with self.assertRaises(ValidationError):
            self.env["sale.order"].with_company(self.company).sudo().ejrf_create_public_request({
                "website_id": self.website.id,
                "origin": "web_quote",
                "name": "Cliente QA",
                "email": "oculto@example.test",
                "phone": "",
                "whatsapp": "",
                "message": "",
                "lines": [{"product_id": unpublished.product_variant_id.id, "quantity": 1}],
            })

    def test_quote_only_product_cannot_be_ordered_and_nonfinite_quantity_rejected(self):
        product = self._product()
        product.ejrf_web_mode = "quote"
        values = {
            "website_id": self.website.id, "origin": "web_order", "name": "Cliente modos QA",
            "email": "modos@example.test", "lines": [{"product_id": product.product_variant_id.id, "quantity": 1}],
        }
        with self.assertRaises(ValidationError):
            self.env["sale.order"].ejrf_create_public_request(values)
        values["origin"] = "web_quote"
        values["lines"][0]["quantity"] = float("nan")
        with self.assertRaises(ValidationError):
            self.env["sale.order"].ejrf_create_public_request(values)

    def test_other_company_article_is_rejected(self):
        other_company = self.env["res.company"].create({"name": "Otra tienda QA"})
        other_product = self._product(name="Artículo otra compañía")
        other_product.with_company(other_company).write({"company_id": other_company.id})
        with self.assertRaises(ValidationError):
            self.env["sale.order"].with_company(self.company).sudo().ejrf_create_public_request({
                "website_id": self.website.id,
                "origin": "web_order",
                "name": "Cliente QA",
                "email": "seguridad@example.test",
                "phone": "",
                "whatsapp": "",
                "message": "",
                "lines": [{"product_id": other_product.product_variant_id.id, "quantity": 1}],
            })
