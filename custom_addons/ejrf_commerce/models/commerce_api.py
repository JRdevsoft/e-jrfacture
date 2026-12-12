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

    @api.model
    def ejrf_partner_balance(self, partner_id):
        partner = self.browse(int(partner_id))
        if not partner.exists():
            raise ValidationError(_("Selecciona un cliente válido."))
        partner.check_access("read")
        if partner.company_id and partner.company_id != self.env.company:
            raise ValidationError(_("Selecciona un cliente de la compañía activa."))
        moves = self.env["account.move"].search([
            ("company_id", "=", self.env.company.id),
            ("partner_id", "=", partner.id),
            ("move_type", "=", "out_invoice"),
            ("state", "=", "posted"),
        ])
        open_moves = moves.filtered(lambda move: move.payment_state not in ("paid", "reversed"))
        return {
            "partner_id": partner.id,
            "partner_name": partner.name,
            "open_count": len(open_moves),
            "open_total": sum(open_moves.mapped("amount_residual_signed")),
            "currency": self.env.company.currency_id.name,
            "symbol": self.env.company.currency_id.symbol,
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
        if "account.move" in self.env.registry.models:
            Move = self.env["account.move"]
            if Move.has_access("read"):
                open_moves = Move.search([
                    ("company_id", "=", company.id),
                    ("move_type", "=", "out_invoice"),
                    ("state", "=", "posted"),
                    ("payment_state", "not in", ["paid", "in_payment", "reversed"]),
                ])
                data["pending_invoices"] = len(open_moves)
                data["receivable"] = sum(open_moves.mapped("amount_residual_signed"))
        if "account.payment" in self.env.registry.models:
            Payment = self.env["account.payment"]
            if Payment.has_access("read"):
                today = fields.Date.today()
                data["collections_today"] = sum(Payment.search([
                    ("company_id", "=", company.id),
                    ("payment_type", "=", "inbound"),
                    ("state", "=", "posted"),
                    ("date", "=", today),
                ]).mapped("amount"))
        return data

    @api.model
    def ejrf_confirmed_orders(self, limit=50):
        if not self.has_access("read"):
            raise AccessError(_("No tienes permiso para consultar ventas."))
        company = self.env.company
        records = self.search([
            ("company_id", "=", company.id),
            ("state", "=", "sale"),
        ], limit=min(max(int(limit), 1), 100), order="date_order desc")
        result = []
        for order in records:
            item = order.ejrf_serialize()
            invoices = order.invoice_ids
            item["invoice_count"] = len(invoices)
            item["invoice_state"] = _("Sin facturar")
            if invoices:
                posted = invoices.filtered(lambda move: move.state == "posted")
                if posted:
                    unpaid = posted.filtered(lambda move: move.payment_state not in ("paid", "reversed"))
                    item["invoice_state"] = _("Facturada")
                    if unpaid:
                        if any(move.payment_state == "partial" for move in unpaid):
                            item["invoice_state"] = _("Parcialmente cobrada")
                        else:
                            item["invoice_state"] = _("Pendiente de cobro")
                    else:
                        item["invoice_state"] = _("Cobrada")
                else:
                    item["invoice_state"] = _("Factura en borrador")
            result.append(item)
        return result

    @api.model
    def ejrf_order_detail(self, order_id):
        order = self.browse(int(order_id))
        if not order.exists():
            raise ValidationError(_("La venta no existe."))
        order.check_access("read")
        if order.company_id != self.env.company:
            raise ValidationError(_("No puedes consultar una venta de otra compañía."))
        data = order.ejrf_serialize()
        data["invoices"] = [self.env["account.move"].browse(move.id).ejrf_serialize() for move in order.invoice_ids]
        data["invoice_count"] = len(order.invoice_ids)
        return data

    @api.model
    def ejrf_invoice_sale(self, order_id):
        order = self.browse(int(order_id))
        if not order.exists():
            raise ValidationError(_("La venta no existe."))
        order.check_access("write")
        if order.company_id != self.env.company:
            raise ValidationError(_("No puedes facturar una venta de otra compañía."))
        if order.state != "sale":
            raise ValidationError(_("Confirma la venta antes de facturarla."))
        if order.invoice_ids.filtered(lambda move: move.state in ("draft", "posted") and move.move_type == "out_invoice"):
            invoice = order.invoice_ids.filtered(lambda move: move.move_type == "out_invoice")[:1]
            return invoice.ejrf_serialize()
        try:
            invoices = order._create_invoices()
        except Exception as error:
            raise ValidationError(_("La venta no puede facturarse en este momento.")) from error
        if not invoices:
            raise ValidationError(_("La venta no puede facturarse en este momento."))
        invoice = invoices.filtered(lambda move: move.move_type == "out_invoice")[:1] or invoices[:1]
        if invoice.state == "draft":
            invoice.action_post()
        return invoice.ejrf_serialize()
