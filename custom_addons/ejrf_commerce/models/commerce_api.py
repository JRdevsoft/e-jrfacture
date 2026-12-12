from odoo import Command, _, api, fields, models
from odoo.exceptions import AccessError, ValidationError


COMPANY_DOMAIN = lambda company: [("company_id", "in", [False, company.id])]


class EjrfPartnerCommerce(models.Model):
    _inherit = "res.partner"

    @api.model
    def ejrf_search_contacts(self, query="", limit=20):
        self.check_access("read")
        company = self.env.company
        term = (query or "").strip()
        domain = COMPANY_DOMAIN(company) + [("active", "=", True), ("is_company", "in", [True, False])]
        if term:
            domain += ["|", "|", ("name", "ilike", term), ("phone", "ilike", term),
                       ("email", "ilike", term)]
        records = self.search(domain, limit=min(max(int(limit), 1), 50), order="name asc")
        return [{
            "id": record.id,
            "name": record.name,
            "phone": record.phone or "",
            "email": record.email or "",
            "street": record.street or "",
            "city": record.city or "",
        } for record in records]

    @api.model
    def ejrf_create_quick_contact(self, values):
        if not isinstance(values, dict):
            raise ValidationError(_("Los datos del cliente no son válidos."))
        name = (values.get("name") or "").strip()
        if not name:
            raise ValidationError(_("Escribe el nombre del cliente."))
        self.check_access("create")
        vals = {
            "name": name,
            "is_company": values.get("company_type") == "company",
            "phone": (values.get("phone") or "").strip(),
            "email": (values.get("email") or "").strip(),
            "street": (values.get("street") or "").strip(),
            "city": (values.get("city") or "").strip(),
            "comment": (values.get("notes") or "").strip(),
            "company_id": self.env.company.id,
        }
        record = self.create(vals)
        return {
            "id": record.id,
            "name": record.name,
            "phone": record.phone or "",
            "email": record.email or "",
            "street": record.street or "",
            "city": record.city or "",
        }


class EjrfProductCommerce(models.Model):
    _inherit = "product.template"

    @api.model
    def ejrf_search_articles(self, query="", limit=20):
        self.check_access("read")
        company = self.env.company
        term = (query or "").strip()
        domain = COMPANY_DOMAIN(company) + [("active", "=", True)]
        if term:
            domain += ["|", "|", ("name", "ilike", term), ("default_code", "ilike", term),
                       ("description_sale", "ilike", term)]
        records = self.search(domain, limit=min(max(int(limit), 1), 50), order="name asc")
        return [{
            "id": record.id,
            "product_id": record.product_variant_id.id,
            "name": record.name,
            "code": record.default_code or "",
            "type": record.type,
            "price": record.list_price,
            "currency": record.currency_id.name or "",
        } for record in records]

    @api.model
    def ejrf_create_article(self, values):
        if not isinstance(values, dict):
            raise ValidationError(_("Los datos del artículo no son válidos."))
        name = (values.get("name") or "").strip()
        if not name:
            raise ValidationError(_("Escribe el nombre del producto o servicio."))
        self.check_access("create")
        article_type = "service" if values.get("type") == "service" else "consu"
        vals = {
            "name": name,
            "type": article_type,
            "list_price": max(float(values.get("price") or 0), 0),
            "default_code": (values.get("code") or "").strip(),
            "description_sale": (values.get("description") or "").strip(),
            "company_id": self.env.company.id,
            "sale_ok": True,
        }
        record = self.create(vals)
        return {
            "id": record.id,
            "product_id": record.product_variant_id.id,
            "name": record.name,
            "code": record.default_code or "",
            "type": record.type,
            "price": record.list_price,
            "currency": record.currency_id.name or "",
        }


class EjrfSaleCommerce(models.Model):
    _inherit = "sale.order"

    def _ejrf_state_label(self):
        labels = {
            "draft": _("Borrador"),
            "sent": _("Enviada"),
            "sale": _("Confirmada"),
            "cancel": _("Cancelada"),
            "done": _("Confirmada"),
        }
        return labels.get(self.state, self.state)

    def ejrf_serialize(self):
        self.ensure_one()
        return {
            "id": self.id,
            "name": self.name,
            "partner_id": self.partner_id.id,
            "partner_name": self.partner_id.name,
            "date": fields.Date.to_string(self.date_order),
            "state": self.state,
            "state_label": self._ejrf_state_label(),
            "subtotal": self.amount_untaxed,
            "tax": self.amount_tax,
            "total": self.amount_total,
            "currency": self.currency_id.name,
            "symbol": self.currency_id.symbol,
            "lines": [{
                "id": line.id,
                "product_id": line.product_id.id,
                "name": line.name,
                "quantity": line.product_uom_qty,
                "price": line.price_unit,
                "subtotal": line.price_subtotal,
                "tax": line.price_tax,
            } for line in self.order_line],
        }

    @api.model
    def ejrf_create_document(self, values):
        if not isinstance(values, dict):
            raise ValidationError(_("Los datos de la venta no son válidos."))
        self.check_access("create")
        company = self.env.company
        partner = self.env["res.partner"].browse(int(values.get("partner_id") or 0))
        if partner and partner.exists():
            partner.check_access("read")
            if partner.company_id and partner.company_id != company:
                raise ValidationError(_("Selecciona un cliente de la compañía activa."))
        elif values.get("quick_sale"):
            partner = self.env["res.partner"].search([
                ("name", "=", "Consumidor final"),
                ("company_id", "=", company.id),
            ], limit=1)
            if not partner:
                partner = self.env["res.partner"].create({
                    "name": "Consumidor final",
                    "is_company": False,
                    "company_id": company.id,
                    "comment": "Contacto controlado creado por e-JRfacture para ventas rápidas.",
                })
        else:
            raise ValidationError(_("Selecciona un cliente para continuar."))

        lines = values.get("lines") or []
        if not lines:
            raise ValidationError(_("Agrega al menos un producto o servicio."))
        line_commands = []
        for item in lines:
            product = self.env["product.product"].browse(int(item.get("product_id") or 0))
            if not product.exists():
                raise ValidationError(_("Selecciona un artículo válido."))
            product.check_access("read")
            if product.company_id and product.company_id != company:
                raise ValidationError(_("Selecciona un artículo de la compañía activa."))
            quantity = float(item.get("quantity") or 0)
            if quantity <= 0:
                raise ValidationError(_("La cantidad debe ser mayor que cero."))
            line_vals = {
                "product_id": product.id,
                "product_uom_qty": quantity,
            }
            if item.get("price") is not None:
                line_vals["price_unit"] = max(float(item["price"]), 0)
            line_commands.append(Command.create(line_vals))
        order = self.create({
            "partner_id": partner.id,
            "company_id": company.id,
            "order_line": line_commands,
        })
        return order.ejrf_serialize()

    @api.model
    def ejrf_confirm(self, order_id):
        order = self.browse(int(order_id))
        if not order.exists():
            raise ValidationError(_("La venta no existe."))
        order.check_access("write")
        if order.company_id != self.env.company:
            raise ValidationError(_("No puedes confirmar una venta de otra compañía."))
        if order.state not in ("draft", "sent"):
            raise ValidationError(_("Esta cotización ya fue confirmada o cancelada."))
        order.action_confirm()
        return order.ejrf_serialize()

    @api.model
    def ejrf_recent_documents(self, limit=10):
        if not self.has_access("read"):
            raise AccessError(_("No tienes permiso para consultar cotizaciones y ventas."))
        company = self.env.company
        records = self.search([("company_id", "=", company.id)], limit=min(max(int(limit), 1), 50),
                              order="date_order desc")
        return [record.ejrf_serialize() for record in records]

    @api.model
    def ejrf_dashboard(self):
        company = self.env.company
        data = {
            "company_name": company.name,
            "currency": company.currency_id.name,
            "symbol": company.currency_id.symbol,
            "recent": [],
            "sales_today": 0,
            "pending_quotes": 0,
            "clients": 0,
            "articles": 0,
        }
        if self.env["res.partner"].has_access("read"):
            data["clients"] = self.env["res.partner"].search_count([
                ("company_id", "in", [False, company.id]), ("active", "=", True)
            ])
        if self.env["product.template"].has_access("read"):
            data["articles"] = self.env["product.template"].search_count([
                ("company_id", "in", [False, company.id]), ("active", "=", True)
            ])
        if self.has_access("read"):
            today = fields.Date.today()
            data["pending_quotes"] = self.search_count([
                ("company_id", "=", company.id), ("state", "=", "draft")
            ])
            data["sales_today"] = self.search_count([
                ("company_id", "=", company.id),
                ("state", "=", "sale"),
                ("date_order", ">=", fields.Datetime.to_string(fields.Datetime.today().replace(hour=0, minute=0, second=0))),
            ])
            data["recent"] = [record.ejrf_serialize() for record in self.search([
                ("company_id", "=", company.id)
            ], limit=8, order="date_order desc")]
        return data
