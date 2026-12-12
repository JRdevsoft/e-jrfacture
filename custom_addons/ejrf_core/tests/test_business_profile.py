import base64
import io

from PIL import Image

from odoo import Command
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestBusinessProfile(TransactionCase):
    def setUp(self):
        super().setUp()
        self.company = self.env.company

    def _profile_values(self, **overrides):
        values = {
            "trade_name": "Tienda de prueba",
            "description": "Venta de productos locales",
            "tagline": "Cerca de ti",
            "whatsapp": "8095550101",
            "business_type": "retail",
            "capabilities": {
                "fast_sales": True,
                "quotations": False,
                "orders": True,
                "credit_sales": False,
                "inventory": True,
                "online_catalog": False,
                "online_sales": False,
                "multiple_branches": False,
            },
            "primary_color": "#2468AC",
            "secondary_color": "#12A884",
        }
        values.update(overrides)
        return values

    def test_onboarding_persists_in_active_company(self):
        self.company.ejrf_save_onboarding(self._profile_values())

        self.assertTrue(self.company.ejrf_onboarding_completed)
        self.assertEqual(self.company.ejrf_trade_name, "Tienda de prueba")
        self.assertEqual(self.company.ejrf_business_type, "retail")
        self.assertEqual(self.company.ejrf_capabilities["inventory"], True)
        self.assertEqual(self.company.primary_color, "#2468AC")

        second_company = self.env["res.company"].create({"name": "Otra empresa"})
        self.env["res.company"].with_company(second_company).ejrf_save_onboarding(
            self._profile_values(trade_name="Otra tienda")
        )
        self.assertEqual(second_company.ejrf_trade_name, "Otra tienda")
        self.assertFalse(self.company.ejrf_trade_name == second_company.ejrf_trade_name)

    def test_invalid_color_and_capability_are_rejected(self):
        with self.assertRaises(ValidationError):
            self.company.ejrf_save_onboarding(self._profile_values(primary_color="url(javascript:alert(1))"))

        values = self._profile_values()
        values["capabilities"]["inventory"] = "yes"
        with self.assertRaises(ValidationError):
            self.company.ejrf_save_onboarding(values)

    def test_regular_internal_user_cannot_change_profile(self):
        regular_user = self.env["res.users"].with_context(no_reset_password=True).create(
            {
                "name": "Regular e-JRfacture User",
                "login": "ejrf-profile-user-test",
                "company_id": self.company.id,
                "company_ids": [Command.set([self.company.id])],
                "group_ids": [Command.set([self.env.ref("base.group_user").id])],
            }
        )

        with self.assertRaises(AccessError):
            self.env["res.company"].with_user(regular_user).ejrf_save_onboarding(self._profile_values())

        with self.assertRaises(AccessError):
            self.company.with_user(regular_user).write({"ejrf_trade_name": "Unauthorized"})

    def test_logo_accepts_supported_image(self):
        image_buffer = io.BytesIO()
        Image.new("RGB", (8, 8), color="white").save(image_buffer, format="PNG")
        encoded_image = base64.b64encode(image_buffer.getvalue()).decode("ascii")

        state = self.company.ejrf_save_onboarding(
            self._profile_values(logo_data=encoded_image)
        )

        self.assertTrue(state["profile"]["has_custom_logo"])
