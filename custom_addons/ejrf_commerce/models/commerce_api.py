import math
from datetime import datetime, time, timedelta

import pytz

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
    def ejrf_update_contact(self, partner_id, values):
        partner = self.browse(int(partner_id)).exists()
        if not partner:
            raise ValidationError(_("Selecciona un cliente válido."))
        partner.check_access("write")
        if partner.company_id and partner.company_id != self.env.company:
            raise ValidationError(_("Selecciona un cliente de la compañía activa."))
        if not isinstance(values, dict) or not (values.get("name") or "").strip():
            raise ValidationError(_("Escribe el nombre del cliente."))
        partner.write({key: str(values.get(key) or "").strip() for key in ("name", "phone", "email", "street", "city")})
        return {"id": partner.id, "name": partner.name}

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

    ejrf_web_mode = fields.Selection(
        [
            ("order", "Venta directa"),
            ("quote", "Solicitud de cotización"),
            ("both", "Pedido y cotización"),
        ],
        string="Modo comercial web",
        default="order",
        help="Define cómo puede solicitarse este artículo desde la tienda pública.",
    )
    ejrf_show_web_price = fields.Boolean(
        string="Mostrar precio en web",
        default=True,
    )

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
            "is_published": record.is_published,
            "web_mode": record.ejrf_web_mode,
        } for record in records]

    @api.model
    def ejrf_set_article_publication(self, product_id, published, web_mode="order"):
        product = self.browse(int(product_id)).exists()
        if not product:
            raise ValidationError(_("Selecciona un artículo válido."))
        product.check_access("write")
        if product.company_id and product.company_id != self.env.company:
            raise ValidationError(_("Selecciona un artículo de la compañía activa."))
        if type(published) is not bool or web_mode not in ("order", "quote", "both"):
            raise ValidationError(_("Revisa cómo deseas publicar el artículo."))
        product.write({"is_published": published, "ejrf_web_mode": web_mode})
        return {"id": product.id, "is_published": product.is_published}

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

    ejrf_web_origin = fields.Selection(
        [
            ("internal", "Interno"),
            ("web_order", "Pedido web"),
            ("web_quote", "Solicitud de cotización web"),
        ],
        string="Origen e-JRfacture",
        default="internal",
        required=True,
        copy=False,
    )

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
                "name": line.name or line.product_id.display_name,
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
        order_id = int(values.get("order_id") or 0)
        order = self.browse(order_id).exists()
        if order_id and not order:
            raise ValidationError(_("La cotización ya no está disponible."))
        if order:
            order.check_access("write")
            if order.company_id != company or order.state not in ("draft", "sent"):
                raise ValidationError(_("Solo puedes ajustar cotizaciones pendientes de la compañía activa."))
            if not order.try_lock_for_update():
                raise ValidationError(_("La cotización se está guardando. Inténtalo nuevamente."))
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
            if not math.isfinite(quantity) or quantity <= 0:
                raise ValidationError(_("La cantidad debe ser mayor que cero."))
            line_vals = {
                "product_id": product.id,
                "product_uom_qty": quantity,
            }
            if item.get("price") is not None:
                price = float(item["price"])
                if not math.isfinite(price) or price < 0:
                    raise ValidationError(_("Indica un precio válido."))
                line_vals["price_unit"] = price
            line_id = int(item.get("id") or 0)
            if order and line_id:
                line = order.order_line.filtered(lambda candidate: candidate.id == line_id)
                if not line or line.product_id != product:
                    raise ValidationError(_("Revisa los artículos de la cotización."))
                line_commands.append(Command.update(line.id, line_vals))
            else:
                line_commands.append(Command.create(line_vals))
        if order:
            retained = {int(item.get("id") or 0) for item in lines}
            removed = [Command.delete(line.id) for line in order.order_line if line.id not in retained]
            order.write({"partner_id": partner.id, "order_line": removed + line_commands})
            return order.ejrf_serialize()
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
        timezone = pytz.timezone(self.env.context.get("tz") or self.env.user.tz or "America/Santo_Domingo")
        today = fields.Datetime.now().replace(tzinfo=pytz.UTC).astimezone(timezone).date()
        start = timezone.localize(datetime.combine(today, time.min)).astimezone(pytz.UTC).replace(tzinfo=None)
        end = timezone.localize(datetime.combine(today + timedelta(days=1), time.min)).astimezone(pytz.UTC).replace(tzinfo=None)
        data = {
            "company_name": company.name,
            "currency": company.currency_id.name,
            "symbol": company.currency_id.symbol,
            "recent": [],
            "sales_today": 0,
            "pending_quotes": 0,
            "web_orders": 0,
            "web_quotes": 0,
            "clients": 0,
            "articles": 0,
            "can_read_sales": self.has_access("read"),
            "can_read_accounting": self.env["account.move"].has_access("read"),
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
            data["pending_quotes"] = self.search_count([
                ("company_id", "=", company.id), ("state", "in", ["draft", "sent"])
            ])
            data["web_orders"] = self.search_count([
                ("company_id", "=", company.id),
                ("ejrf_web_origin", "=", "web_order"),
                ("state", "in", ["draft", "sent"]),
            ])
            data["web_quotes"] = self.search_count([
                ("company_id", "=", company.id),
                ("ejrf_web_origin", "=", "web_quote"),
                ("state", "in", ["draft", "sent"]),
            ])
            data["sales_today"] = self.search_count([
                ("company_id", "=", company.id),
                ("state", "=", "sale"),
                ("date_order", ">=", start),
                ("date_order", "<", end),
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
                data["collections_today"] = sum(Payment.search([
                    ("company_id", "=", company.id),
                    ("payment_type", "=", "inbound"),
                    ("state", "in", ["paid", "reconciled"]),
                    ("date", "=", today),
                ]).mapped("amount_company_currency_signed"))
        return data

    @api.model
    def ejrf_create_public_request(self, values):
        if not isinstance(values, dict):
            raise ValidationError(_("Los datos enviados no son válidos."))

        company = self.env.company
        website = self.env["website"].browse(int(values.get("website_id") or 0))
        if not website.exists() or website.company_id and website.company_id != company:
            raise ValidationError(_("No pudimos identificar la tienda solicitada."))

        name = (values.get("name") or "").strip()
        email = (values.get("email") or "").strip()
        phone = (values.get("phone") or "").strip()
        whatsapp = (values.get("whatsapp") or "").strip()
        company_name = (values.get("company_name") or "").strip()
        message = (values.get("message") or "").strip()
        if len(name) < 2 or len(name) > 120:
            raise ValidationError(_("Escribe tu nombre completo."))
        if len(email) > 254 or email and ("@" not in email or " " in email):
            raise ValidationError(_("Revisa tu correo electrónico."))
        if len(phone) > 40 or len(whatsapp) > 40:
            raise ValidationError(_("Revisa los datos de teléfono."))
        if len(company_name) > 120 or len(message) > 2000:
            raise ValidationError(_("Uno de los datos excede el tamaño permitido."))

        partner_domain = [("company_id", "in", [False, company.id]), ("active", "=", True)]
        partner = self.env["res.partner"]
        matches = partner.search(partner_domain + [("email", "=ilike", email)], limit=2) if email else partner
        if not matches and phone:
            matches = partner.search(partner_domain + [("phone", "=ilike", phone)], limit=2)
        partner = matches if len(matches) == 1 else partner
        if not partner:
            partner = partner.create({
                "name": company_name or name,
                "is_company": bool(company_name),
                "phone": phone or False,
                "email": email or False,
                "company_id": company.id,
                "comment": "Contacto creado desde una solicitud pública de e-JRfacture."
                + (" WhatsApp indicado: " + whatsapp if whatsapp else ""),
            })

        line_commands = []
        requested_origin = values.get("origin")
        origin = "web_quote" if requested_origin == "web_quote" else "web_order"
        items = values.get("lines") or []
        if not isinstance(items, list) or not items:
            raise ValidationError(_("Selecciona al menos un artículo."))
        for item in items:
            if not isinstance(item, dict):
                raise ValidationError(_("Revisa los artículos solicitados."))
            product = self.env["product.product"].browse(int(item.get("product_id") or 0))
            if not product.exists():
                raise ValidationError(_("Selecciona un artículo publicado válido."))
            if product.company_id and product.company_id != company:
                raise ValidationError(_("El artículo no pertenece a esta tienda."))
            template = product.product_tmpl_id
            if not template.is_published or not template.active or not template.sale_ok:
                raise ValidationError(_("El artículo ya no está disponible."))
            if template.ejrf_web_mode not in (("quote", "both") if origin == "web_quote" else ("order", "both")):
                raise ValidationError(_("Esta opción no está disponible para el artículo."))
            if template.website_id and template.website_id != website:
                raise ValidationError(_("El artículo no pertenece a esta tienda."))
            quantity = float(item.get("quantity") or 0)
            if not math.isfinite(quantity) or quantity <= 0 or quantity > 10000:
                raise ValidationError(_("Indica una cantidad válida."))
            line_commands.append(Command.create({
                "product_id": product.id,
                "product_uom_qty": quantity,
            }))

        order = self.create({
            "partner_id": partner.id,
            "company_id": company.id,
            "ejrf_web_origin": origin,
            "website_id": website.id,
            "origin": "Web / solicitud de cotización" if origin == "web_quote" else "Web / pedido",
            "note": message or False,
            "order_line": line_commands,
        })
        return {
            "order_id": order.id,
            "name": order.name,
            "origin": origin,
        }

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
            invoices = order.invoice_ids if self.env["account.move"].has_access("read") else self.env["account.move"]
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
        can_read_invoices = self.env["account.move"].has_access("read")
        data["invoices"] = [move.ejrf_serialize() for move in order.invoice_ids] if can_read_invoices else []
        data["invoice_count"] = len(data["invoices"])
        return data

    @api.model
    def ejrf_invoice_sale(self, order_id):
        order = self.browse(int(order_id))
        if not order.exists():
            raise ValidationError(_("La venta no existe."))
        order.check_access("write")
        self.env["account.move"].check_access("create")
        if not order.try_lock_for_update():
            raise ValidationError(_("La venta se está facturando. Inténtalo nuevamente."))
        order.invalidate_recordset()
        if order.company_id != self.env.company:
            raise ValidationError(_("No puedes facturar una venta de otra compañía."))
        if order.state != "sale":
            raise ValidationError(_("Confirma la venta antes de facturarla."))
        active_invoices = order.invoice_ids.filtered(lambda move: move.state in ("draft", "posted") and move.move_type == "out_invoice")
        if active_invoices:
            invoice = active_invoices[:1]
            if invoice.state == "draft":
                invoice.action_post()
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
