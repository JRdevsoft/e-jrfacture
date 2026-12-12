from odoo import http
from odoo.http import request


class EjrfWebsiteController(http.Controller):
    @http.route(
        "/ejrfacture",
        type="http",
        auth="public",
        website=True,
        sitemap=True,
        readonly=True,
    )
    def homepage(self, **kwargs):
        company = request.env.website.company_id.sudo()
        profile = company._ejrf_company_profile(company)
        business_name = company.ejrf_trade_name or "e-JRfacture"
        business_tagline = profile["tagline"] or "Gestiona tu negocio de forma sencilla."
        return request.render(
            "ejrf_website.public_homepage",
            {
                "business_name": business_name,
                "business_tagline": business_tagline,
                "business_description": profile["description"],
                "company": company,
                "has_custom_logo": profile["has_custom_logo"],
                "title": business_name,
                "meta_description": profile["description"],
                "no_header": True,
                "no_footer": True,
                "primary_color": profile["primary_color"],
                "secondary_color": profile["secondary_color"],
                "primary_contrast": profile["primary_contrast"],
            },
        )
