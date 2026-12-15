"""Explicit account tools. Business owners never get generic res.users write ACLs."""
from odoo import _, api, Command, models
from odoo.exceptions import AccessError, ValidationError
from odoo.tools import email_normalize


class ResUsers(models.Model):
    _inherit = "res.users"

    @api.model
    def ejrf_access_context(self):
        if not self.env.user._is_internal():
            raise AccessError(_("This access is for the business team only."))
        return {"owner": self.env.user.has_group("ejrf_commerce.group_ejrf_administrator"),
                "system": self.env.user.has_group("base.group_system"),
                "user_admin": self.env.user.has_group("base.group_erp_manager"),
                "lang": self.env.user.lang,
                "languages": [{"code": lang.code, "name": lang.name.split("/")[-1].strip()}
                              for lang in self.env["res.lang"].search([], order="code")]}

    @api.model
    def ejrf_set_language(self, code):
        if not self.env.user._is_internal() or not self.env["res.lang"].search_count([("code", "=", code)]):
            raise AccessError(_("Select an available language."))
        self.env.user.write({"lang": code})
        return True

    @api.model
    def _ejrf_roles(self):
        roles = {
            "owner": ("ejrf_commerce.group_ejrf_administrator", _("Business administrator")),
            "sales": ("ejrf_commerce.group_ejrf_sales", _("Sales")),
            "billing": ("ejrf_commerce.group_ejrf_billing", _("Invoicing / Collections")),
            "query": ("ejrf_commerce.group_ejrf_consulta", _("Read only")),
        }
        if self.env.ref("ejrf_ecf.group_ecf_billing", raise_if_not_found=False):
            roles["fiscal"] = ("ejrf_ecf.group_ecf_billing", _("Tax"))
        return roles

    @api.model
    def _ejrf_team_admin(self):
        if not self.env.user.has_group("ejrf_commerce.group_ejrf_administrator") and not self.env.user.has_group("base.group_system"):
            raise AccessError(_("Only the business administrator can manage employees."))
        self.env.company.check_access("read")

    @api.model
    def ejrf_team(self):
        self._ejrf_team_admin()
        users = self.sudo().with_context(active_test=False).search([
            ("company_ids", "=", self.env.company.id), ("share", "=", False),
        ], order="name", limit=100)
        # Exclude system operators and users shared with any other company.
        users = users.filtered(lambda u: not u._is_system() and not u.has_group("base.group_erp_manager") and u.company_ids.ids == [self.env.company.id])
        roles = self._ejrf_roles()
        return {"roles": [{"key": k, "label": v[1]} for k, v in roles.items()], "users": [
            {"id": u.id, "name": u.name, "active": u.active,
             "role": next((roles[key][1] for key in ("owner", "fiscal", "sales", "billing", "query") if key in roles and u.has_group(roles[key][0])), _("Employee"))}
            for u in users
        ]}

    @api.model
    def ejrf_create_employee(self, values):
        self._ejrf_team_admin()
        return self._ejrf_create_scoped_user(values)

    @api.model
    def ejrf_provision_owner(self, values):
        """Operator tool after a database has been provisioned, not a public signup."""
        if not self.env.user.has_group("base.group_system"):
            raise AccessError(_("Only the platform operator can create the initial owner."))
        if not isinstance(values, dict):
            raise ValidationError(_("Check the owner details."))
        return self._ejrf_create_scoped_user(dict(values, role="owner"))

    @api.model
    def _ejrf_create_scoped_user(self, values):
        if not isinstance(values, dict) or set(values) - {"name", "email", "phone", "lang", "role", "password"}:
            raise ValidationError(_("Check the account details."))
        name = self.env["res.company"]._ejrf_clean_text(values.get("name"), 120, required=True)
        email = email_normalize(values.get("email") or "")
        if not email or len(email) > 254:
            raise ValidationError(_("Enter a valid email address."))
        role = values.get("role")
        if role not in self._ejrf_roles():
            raise ValidationError(_("Select an allowed role."))
        lang = values.get("lang", "es_ES")
        if not self.env["res.lang"].search_count([("code", "=", lang)]):
            raise ValidationError(_("Select an available language."))
        password = values.get("password")
        if password:
            if not isinstance(password, str) or len(password) < 20 or len(password) > 256 or not all((any(c.isupper() for c in password), any(c.islower() for c in password), any(c.isdigit() for c in password), any(not c.isalnum() for c in password))):
                raise ValidationError(_("Use a password of at least 20 characters with uppercase and lowercase letters, numbers and symbols."))
        if self.sudo().with_context(active_test=False).search_count([("login", "=", email)]):
            raise ValidationError(_("This email already has an account. Ask your administrator for help."))
        groups = [self.env.ref("base.group_user").id, self.env.ref(self._ejrf_roles()[role][0]).id]
        if role == "fiscal":
            groups.append(self.env.ref("ejrf_commerce.group_ejrf_billing").id)
        home = self.env.ref("ejrf_ui.action_ejrf_home", raise_if_not_found=False)
        user = self.sudo().with_context(no_reset_password=True).create({
            "name": name, "login": email, "email": email, "password": False,
            "phone": self.env["res.company"]._ejrf_clean_text(values.get("phone", ""), 40),
            "lang": lang, "company_id": self.env.company.id,
            "company_ids": [Command.set([self.env.company.id])], "group_ids": [Command.set(groups)],
            "action_id": home.id if home else False,
        })
        user.partner_id.sudo().signup_prepare(signup_type="signup")
        signup_url = user.partner_id.sudo()._get_signup_url()
        if "ejrf.notification.outbox" in self.env:
            event_type = "OWNER_INVITATION" if role == "owner" else "EMPLOYEE_INVITATION"
            self.env["ejrf.notification.outbox"].sudo().ejrf_enqueue(
                event_type,
                email,
                {"recipient_name": name, "business_name": self.env.company.ejrf_trade_name or self.env.company.name,
                 "portal_url": signup_url or "", "locale": lang},
                locale=lang,
                subject="Invitación a e-JRfacture" if lang == "es_ES" else "e-JRfacture invitation",
                idempotency_key="{}:{}:{}:{}".format(self.env.cr.dbname, event_type, user.id, user.partner_id.id),
            )
        return {"id": user.id, "name": user.name}
