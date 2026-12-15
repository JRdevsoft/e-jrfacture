from odoo import _, http
from odoo.http import request
from odoo.addons.website.controllers.main import Website, WebsiteSession
from odoo.addons.website_sale.controllers.main import WebsiteSale
from werkzeug.urls import url_encode


class EjrfAccess(Website):
    @http.route()
    def index(self, **kw):
        target = request.env.website.homepage_url
        return request.redirect(target if target in ("/negocio", "/ejrfacture") else "/negocio", code=302)

    @http.route()
    def web_login(self, *args, **kw):
        response = super().web_login(*args, **kw)
        if response.qcontext is not None:
            response.qcontext.update({"no_header": True, "no_footer": True, "signup_enabled": False})
            if response.qcontext.get("error"):
                response.qcontext["error"] = _("The email address or password is incorrect.")
        return response

    def _login_redirect(self, uid, redirect=None):
        user = request.env["res.users"].browse(uid)
        if user._is_internal() and redirect in (None, "", "/web", "/odoo", "/my"):
            redirect = "/odoo/action-ejrf_ui.action_ejrf_home"
        elif not user._is_internal():
            # A Portal account cannot land in the private application.
            if not redirect or not redirect.startswith("/my"):
                redirect = "/my"
        return super()._login_redirect(uid, redirect=redirect)

    @http.route("/mi-cuenta", type="http", auth="public", website=True, sitemap=False)
    def customer_access(self, **kw):
        if not request.env.user._is_public():
            return request.redirect("/my")
        return request.redirect("/web/login?redirect=/my")

    @http.route("/mi-cuenta/solicitar", type="http", auth="public", website=True, methods=["GET", "POST"], csrf=True, sitemap=False)
    def request_customer_access(self, **kw):
        # Never associate an arbitrary email with existing documents. Only the
        # freshly submitted order in this session can request an invitation.
        order_id = request.session.get("ejrf_public_request_id")
        order = request.env["sale.order"].sudo().browse(order_id).exists() if order_id else False
        eligible = bool(order and order.company_id == request.env.website.company_id and order.website_id == request.env.website)
        sent = False
        if request.httprequest.method == "POST" and eligible:
            order.message_post(body=_("The customer requests a Portal invitation to view their documents."), subtype_xmlid="mail.mt_note")
            request.session.pop("ejrf_public_request_id", None)
            sent = True
        return request.render("ejrf_website.customer_access_request", {
            "eligible": eligible, "sent": sent, "no_header": True, "no_footer": True,
        })


class EjrfSession(WebsiteSession):
    @http.route(website=True, multilang=False, readonly=False)
    def logout(self, redirect=None, **kw):
        homepage = request.env.website.homepage_url
        target = homepage if homepage in ("/ejrfacture", "/negocio") else "/ejrfacture"
        return super().logout(redirect=redirect or target, **kw)


class EjrfCorporate(http.Controller):
    @http.route(["/ejrfacture", "/acerca-de", "/contacto"], type="http", auth="public", website=True, sitemap=True, readonly=True)
    def corporate(self, **kw):
        # One template per page makes all visible text standard QWeb i18n.
        path = request.httprequest.path.rstrip("/")
        page = "about" if path.endswith("/acerca-de") else "contact" if path.endswith("/contacto") else "home"
        return request.render("ejrf_website.corporate_" + page, {"no_header": True, "no_footer": True})

    @http.route(["/contactus", "/aboutus"], type="http", auth="public", website=True, sitemap=False)
    def legacy_contact(self, **kw):
        return request.redirect("/acerca-de" if request.httprequest.path.endswith("/aboutus") else "/contacto", code=301)


class EjrfStorefront(WebsiteSale):
    @http.route()
    def shop(self, page=0, category=None, search="", **kw):
        query = {"search": search} if search else {}
        return request.redirect("/tienda" + ("?" + url_encode(query) if query else ""), code=301)
