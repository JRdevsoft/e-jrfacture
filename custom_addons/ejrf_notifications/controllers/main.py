from odoo import _, http
from odoo import fields
from datetime import timedelta
from odoo.http import request
from odoo.addons.auth_signup.controllers.main import AuthSignupHome


class EjrfAuthSignup(AuthSignupHome):
    @http.route("/web/reset_password", type="http", auth="public", website=True, sitemap=False, methods=["GET", "POST"], csrf=True)
    def web_auth_reset_password(self, *args, **kw):
        if request.httprequest.method == "POST" and not kw.get("token"):
            login = (kw.get("login") or "").strip()
            neutral = _("If an account exists for this email, you will receive instructions to recover access.")
            users = request.env["res.users"].sudo().search([("active", "=", True), ("login", "=ilike", login)], limit=2)
            if len(users) == 1 and users.email:
                users.partner_id.signup_prepare(signup_type="reset")
                url = users.partner_id._get_signup_url()
                locale = users.lang if users.lang in ("es_ES", "en_US") else "es_ES"
                request.env["ejrf.notification.outbox"].sudo().ejrf_enqueue(
                    "PASSWORD_RESET",
                    users.email,
                    {"recipient_name": users.name, "portal_url": url or ""},
                    locale=locale,
                    idempotency_key="{}:PASSWORD_RESET:{}:{}".format(request.env.cr.dbname, users.id, users.partner_id.write_date),
                    expiration_at=fields.Datetime.now() + timedelta(hours=4),
                )
            return request.render("auth_signup.reset_password", {
                "message": neutral,
                "reset_password_enabled": True,
                "signup_enabled": False,
                "no_header": True,
                "no_footer": True,
            })
        return super().web_auth_reset_password(*args, **kw)
