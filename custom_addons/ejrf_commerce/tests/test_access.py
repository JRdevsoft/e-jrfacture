import secrets

from odoo import Command
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestEjrfAccess(TransactionCase):
    def setUp(self):
        super().setUp()
        self.Users = self.env["res.users"]
        self.env["res.lang"]._activate_lang("es_ES")
        result = self.Users.with_user(self.env.ref("base.user_admin")).ejrf_provision_owner(self.values("owner"))
        self.owner = self.Users.browse(result["id"])

    def values(self, role):
        return {"name": "QA access " + role, "email": secrets.token_hex(8) + "@example.test",
                "password": "Aa7!" + secrets.token_urlsafe(24), "role": role, "lang": "es_ES"}

    def test_owner_and_all_employees_have_no_system_privileges(self):
        context = self.Users.with_user(self.owner).ejrf_access_context()
        self.assertTrue(context["owner"])
        self.assertFalse(context["system"])
        self.assertFalse(context["user_admin"])
        for role in self.Users._ejrf_roles():
            result = self.Users.with_user(self.owner).ejrf_create_employee(self.values(role))
            user = self.Users.browse(result["id"])
            self.assertFalse(user.has_group("base.group_system"))
            self.assertFalse(user.has_group("base.group_erp_manager"))
            self.assertEqual(user.company_ids, self.env.company)
            listed = next(item for item in self.Users.with_user(self.owner).ejrf_team()["users"] if item["id"] == user.id)
            self.assertEqual(listed["role"], self.Users.with_user(self.owner)._ejrf_roles()[role][1])
        self.assertNotIn(self.env.ref("base.user_admin").id, [u["id"] for u in self.Users.with_user(self.owner).ejrf_team()["users"]])

    def test_business_admin_cannot_inject_groups_or_provision_owner(self):
        for addition in ({"group_ids": [Command.link(self.env.ref("base.group_system").id)]}, {"company_id": 999}, {"role": "superadmin"}):
            with self.assertRaises(ValidationError):
                self.Users.with_user(self.owner).ejrf_create_employee(dict(self.values("sales"), **addition))
        with self.assertRaises(AccessError):
            self.Users.with_user(self.owner).ejrf_provision_owner(self.values("owner"))
        with self.assertRaises(AccessError):
            self.owner.with_user(self.owner).write({"group_ids": [Command.link(self.env.ref("base.group_system").id)]})

    def test_sales_and_portal_cannot_manage_team(self):
        for xmlid in ("ejrf_commerce.group_ejrf_sales", "base.group_portal"):
            user = self.Users.with_context(no_reset_password=True).create({
                "name": "QA no team", "login": secrets.token_hex(8),
                "company_id": self.env.company.id, "company_ids": [Command.set(self.env.company.ids)],
                "group_ids": [Command.set(self.env.ref(xmlid).ids)],
            })
            with self.assertRaises(AccessError):
                self.Users.with_user(user).ejrf_team()
            with self.assertRaises(AccessError):
                self.Users.with_user(user).ejrf_create_employee(self.values("sales"))

    def test_password_and_language_validation_and_self_language(self):
        with self.assertRaises(ValidationError):
            self.Users.with_user(self.owner).ejrf_create_employee(dict(self.values("sales"), password="short"))
        with self.assertRaises(ValidationError):
            self.Users.with_user(self.owner).ejrf_create_employee(dict(self.values("sales"), lang="unknown"))
        self.Users.with_user(self.owner).ejrf_set_language("en_US")
        self.assertEqual(self.owner.lang, "en_US")

    def test_owner_first_login_requires_company_onboarding(self):
        self.env.company.ejrf_onboarding_completed = False
        state = self.env["res.company"].with_user(self.owner).ejrf_get_onboarding_state()
        self.assertFalse(state["onboarding_completed"])
        self.assertTrue(state["can_configure"])
