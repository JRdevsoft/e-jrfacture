from odoo import _, api, Command, models
from odoo.exceptions import AccessError, ValidationError


class Website(models.Model):
    _inherit = "website"

    @api.model
    def ejrf_provision_business(self, values):
        """Fixed operator tool, called only after authenticated local provisioning."""
        if not self.env.user.has_group("base.group_system"):
            raise AccessError(_("Only the platform operator can prepare a business."))
        allowed = {"business_name", "owner_name", "owner_email", "phone", "lang", "owner_password", "operator_login", "operator_password"}
        if not isinstance(values, dict) or set(values) != allowed:
            raise ValidationError(_("Check the initial business details."))
        clean = self.env["res.company"]._ejrf_clean_text
        name = clean(values["business_name"], 120, required=True)
        owner = self.env["res.users"].ejrf_provision_owner({
            "name": values["owner_name"], "email": values["owner_email"], "phone": values["phone"],
            "lang": values["lang"], "password": values["owner_password"],
        })
        company = self.env.company
        company.write({"name": name, "ejrf_trade_name": name, "phone": clean(values["phone"], 40),
                       "email": False, "website": False, "ejrf_onboarding_completed": False})
        website = self.search([("company_id", "=", company.id)], limit=1)
        if not website:
            raise ValidationError(_("The business website was not found."))
        language = self.env["res.lang"].search([("code", "=", values["lang"])], limit=1)
        website.write({"name": name, "homepage_url": "/negocio", "default_lang_id": language.id})
        if not isinstance(values["operator_password"], str) or len(values["operator_password"]) < 24:
            raise ValidationError(_("Set up secure operator access."))
        self.env.user.write({"name": "Operador e-JRfacture", "login": values["operator_login"], "password": values["operator_password"]})
        return {"owner_id": owner["id"], "onboarding_required": True}

    @api.model
    def _ejrf_initialize_access(self):
        if not self.env.su and not self.env.user.has_group("base.group_system"):
            raise AccessError("Only the platform operator can configure initial access.")
        spanish = self.env["res.lang"]._activate_and_install_lang("es_ES")
        english = self.env["res.lang"]._activate_and_install_lang("en_US")
        settings = self.env["ir.config_parameter"]
        website = self.search([], limit=1)
        if website and website.homepage_url == "/ejrfacture" and website.name in ("My Website", "Mi sitio web"):
            website.name = "e-JRfacture"
        if settings.get_bool("ejrf.access_initialized"):
            return
        if website:
            values = {"language_ids": [Command.link(spanish.id), Command.link(english.id)], "default_lang_id": spanish.id}
            if not website.homepage_url or website.homepage_url == "/":
                values["homepage_url"] = "/ejrfacture"
            website.write(values)
        settings.set_bool("ejrf.access_initialized", True)


class ResUsers(models.Model):
    _inherit = "res.users"

    @api.model
    def _get_signup_invitation_scope(self):
        # Invitation tokens keep working; uninvited signups are always closed.
        return "b2b"
