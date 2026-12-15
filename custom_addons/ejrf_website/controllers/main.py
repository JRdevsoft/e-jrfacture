import math

from odoo import _, http
from odoo.http import request
from odoo.exceptions import AccessError, ValidationError


class EjrfWebsiteController(http.Controller):
    @http.route(
        "/negocio",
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
        business_tagline = profile["tagline"] or _("Products and services for you.")
        website = request.env.website
        products, services = self._featured_articles(website, company)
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
                "profile": profile,
                "products": products,
                "services": services,
                "business_type": profile["business_type"],
            },
        )

    def _company_for_public_request(self):
        website = request.env.website
        company = website.company_id
        if not company:
            company = request.env.company
        return website, company

    def _published_domain(self, website, company):
        return [
            ("sale_ok", "=", True),
            ("is_published", "=", True),
            ("active", "=", True),
            ("company_id", "in", [False, company.id]),
            "|",
            ("website_id", "=", False),
            ("website_id", "=", website.id),
        ]

    def _featured_articles(self, website, company):
        domain = self._published_domain(website, company)
        products = request.env["product.template"].search(
            domain + [("type", "!=", "service")],
            limit=4,
            order="website_sequence desc, name asc",
        )
        services = request.env["product.template"].search(
            domain + [("type", "=", "service")],
            limit=4,
            order="website_sequence desc, name asc",
        )
        return products, services

    @http.route(
        "/tienda",
        type="http",
        auth="public",
        website=True,
        sitemap=True,
        readonly=True,
    )
    def catalog(self, search="", category=None, page=1, **kwargs):
        website, company = self._company_for_public_request()
        profile = company._ejrf_company_profile(company)
        domain = self._published_domain(website, company)
        term = (search or "").strip()
        if term:
            domain += [
                "|",
                "|",
                ("name", "ilike", term),
                ("description_sale", "ilike", term),
                ("default_code", "ilike", term),
            ]
        if category:
            try:
                category_id = int(category)
                domain.append(("public_categ_ids", "in", [category_id]))
            except (TypeError, ValueError):
                category_id = 0
        else:
            category_id = 0

        try:
            page = max(int(page), 1)
        except (TypeError, ValueError):
            page = 1
        per_page = 12
        offset = (page - 1) * per_page
        products = request.env["product.template"].search(
            domain,
            offset=offset,
            limit=per_page,
            order="website_sequence desc, name asc",
        )
        count = request.env["product.template"].search_count(domain)
        categories = request.env["product.public.category"].search(
            [],
            limit=50,
            order="sequence, name",
        ).filtered(lambda category: getattr(category, "website_published", False))
        page_count = max((count + per_page - 1) // per_page, 1)
        return request.render(
            "ejrf_website.public_catalog",
            {
                "company": company,
                "profile": profile,
                "business_name": company.ejrf_trade_name or "e-JRfacture",
                "products": products,
                "categories": categories,
                "selected_category": category_id,
                "search": term,
                "page": page,
                "page_count": page_count,
                "no_header": True,
                "no_footer": True,
            },
        )

    @http.route(
        "/tienda/articulo/<int:product_id>",
        type="http",
        auth="public",
        website=True,
        sitemap=True,
        readonly=True,
    )
    def product_detail(self, product_id, **kwargs):
        website, company = self._company_for_public_request()
        product = request.env["product.template"].browse(product_id)
        if (
            not product.exists()
            or not product.is_published
            or not product.sale_ok
            or product.active is False
            or (product.company_id and product.company_id != company)
            or (product.website_id and product.website_id != website)
        ):
            return request.redirect("/tienda")
        profile = company._ejrf_company_profile(company)
        return request.render(
            "ejrf_website.public_product",
            {
                "company": company,
                "profile": profile,
                "business_name": company.ejrf_trade_name or "e-JRfacture",
                "product": product,
                "no_header": True,
                "no_footer": True,
            },
        )

    def _public_request(self, origin, kwargs):
        website, company = self._company_for_public_request()
        quantity = kwargs.get("quantity", "1")
        try:
            quantity = float(quantity)
        except (TypeError, ValueError):
            raise ValidationError(_("Enter a valid quantity."))
        if not math.isfinite(quantity) or quantity <= 0 or quantity > 10000:
            raise ValidationError(_("Enter a valid quantity."))
        product_id = kwargs.get("product_id")
        lines = []
        if product_id:
            try:
                template = request.env["product.template"].browse(int(product_id))
                if not template.exists():
                    raise ValidationError(_("Select a valid item."))
                lines.append({
                    "product_id": template.product_variant_id.id,
                    "quantity": quantity,
                })
            except (TypeError, ValueError):
                raise ValidationError(_("Select a valid item."))
        if not lines:
            raise ValidationError(_("Select at least one item."))
        values = {
            "website_id": website.id,
            "origin": origin,
            "name": kwargs.get("name"),
            "company_name": kwargs.get("company"),
            "phone": kwargs.get("phone"),
            "whatsapp": kwargs.get("whatsapp"),
            "email": kwargs.get("email"),
            "message": kwargs.get("message"),
            "lines": lines,
        }
        return (
            request.env["sale.order"]
            .with_company(company)
            .sudo()
            .ejrf_create_public_request(values)
        )

    @http.route(
        "/tienda/cotizacion",
        type="http",
        auth="public",
        website=True,
        methods=["GET", "POST"],
        csrf=True,
    )
    def quote_request(self, product_id=None, **kwargs):
        if http.request.httprequest.method == "POST":
            try:
                with request.env.cr.savepoint():
                    result = self._public_request("web_quote", dict(kwargs, product_id=product_id))
                request.session["ejrf_public_request_id"] = result["order_id"]
                return request.render(
                    "ejrf_website.public_request_received",
                    {
                        "title": _("Quote request received"),
                        "message": _("We received your request. The business will review it and contact you."),
                        "request_name": result["name"],
                    },
                )
            except (AccessError, ValidationError) as error:
                kwargs["error"] = error.args[0] if error.args else _("We could not process your request.")
        return self._render_request_form("quote", product_id, kwargs)

    @http.route(
        "/tienda/pedido",
        type="http",
        auth="public",
        website=True,
        methods=["POST"],
        csrf=True,
    )
    def order_request(self, product_id=None, **kwargs):
        try:
            with request.env.cr.savepoint():
                result = self._public_request("web_order", dict(kwargs, product_id=product_id))
            request.session["ejrf_public_request_id"] = result["order_id"]
            return request.render(
                "ejrf_website.public_request_received",
                {
                    "title": _("Order received"),
                    "message": _("Order received successfully."),
                    "request_name": result["name"],
                },
            )
        except (AccessError, ValidationError) as error:
            kwargs["error"] = error.args[0] if error.args else _("We could not process your request.")
        return self._render_request_form("order", product_id, kwargs)

    def _render_request_form(self, mode, product_id, kwargs):
        website, company = self._company_for_public_request()
        profile = company._ejrf_company_profile(company)
        product = request.env["product.template"]
        if product_id:
            try:
                candidate_id = int(product_id)
            except (TypeError, ValueError):
                candidate_id = 0
            candidate = product.search(self._published_domain(website, company) + [("id", "=", candidate_id)], limit=1)
            if (
                candidate.exists()
                and candidate.is_published
                and (not candidate.company_id or candidate.company_id == company)
                and (not candidate.website_id or candidate.website_id == website)
            ):
                product = candidate
            else:
                product = request.env["product.template"]
        else:
            product = request.env["product.template"]
        return request.render(
            "ejrf_website.public_request_form",
            {
                "company": company,
                "profile": profile,
                "business_name": company.ejrf_trade_name or "e-JRfacture",
                "mode": mode,
                "product": product,
                "values": kwargs,
                "available_products": request.env["product.template"].search(
                    self._published_domain(website, company) + [("ejrf_web_mode", "in", ["quote", "both"])],
                    limit=50, order="name",
                ) if not product else request.env["product.template"],
                "no_header": True,
                "no_footer": True,
            },
        )
