from odoo import api, models
from odoo.exceptions import ValidationError


class EjrfNotificationSale(models.Model):
    _inherit = "sale.order"

    def _ejrf_notification_enqueue_partner(self, event_type, partner=None, extra=None):
        partner = partner or self.partner_id
        recipient = partner.email if partner and partner.email else False
        if not recipient:
            return False
        payload = {"customer_name": partner.name, "business_name": self.company_id.ejrf_trade_name or self.company_id.name,
                   "document_number": self.name or "", "portal_url": self.get_base_url() + "/my/orders/" + str(self.id)}
        payload.update(extra or {})
        locale = partner.lang if partner.lang in ("es_ES", "en_US") else "es_ES"
        key = "{}:{}:{}:{}".format(self.env.cr.dbname, event_type, self.id, partner.id)
        return self.env["ejrf.notification.outbox"].sudo().ejrf_enqueue(
            event_type, recipient, payload, locale=locale,
            idempotency_key=key,
        )

    @api.model
    def ejrf_create_document(self, values):
        result = super().ejrf_create_document(values)
        order = self.browse(result["id"])
        if order.ejrf_web_origin == "web_quote":
            order._ejrf_notification_enqueue_partner("QUOTE_REQUEST_RECEIVED")
        elif order.ejrf_web_origin == "web_order":
            order._ejrf_notification_enqueue_partner("ORDER_RECEIVED")
        return result

    @api.model
    def ejrf_create_public_request(self, values):
        result = super().ejrf_create_public_request(values)
        order = self.browse(result["order_id"])
        event_type = "ORDER_RECEIVED" if result["origin"] == "web_order" else "QUOTE_REQUEST_RECEIVED"
        order._ejrf_notification_enqueue_partner(event_type)
        if event_type == "QUOTE_REQUEST_RECEIVED":
            for user in self.env["res.users"].sudo().search([
                ("company_ids", "=", self.env.company.id),
                ("group_ids", "in", self.env.ref("ejrf_commerce.group_ejrf_administrator").ids),
                ("share", "=", False),
            ], limit=10):
                if user.email:
                    self.env["ejrf.notification.outbox"].sudo().ejrf_enqueue(
                        event_type, user.email,
                        {"customer_name": order.partner_id.name, "business_name": self.env.company.name,
                         "document_number": order.name or "", "portal_url": order.get_base_url() + "/my/orders/" + str(order.id)},
                        locale=user.lang if user.lang in ("es_ES", "en_US") else "es_ES",
                        idempotency_key="{}:{}:{}:business:{}".format(self.env.cr.dbname, event_type, order.id, user.id),
                    )
        return result

    @api.model
    def ejrf_confirm(self, order_id):
        result = super().ejrf_confirm(order_id)
        order = self.browse(int(order_id))
        if order.ejrf_web_origin in ("web_order", "internal"):
            order._ejrf_notification_enqueue_partner("ORDER_RECEIVED")
        return result

    @api.model
    def ejrf_invoice_sale(self, order_id):
        result = super().ejrf_invoice_sale(order_id)
        order = self.browse(int(order_id))
        invoice = order.invoice_ids.filtered(lambda move: move.move_type == "out_invoice")[:1]
        if invoice:
            order._ejrf_notification_enqueue_partner(
                "INVOICE_READY",
                extra={"document_number": invoice.name},
            )
        return result


class EjrfNotificationAccountMove(models.Model):
    _inherit = "account.move"

    @api.model
    def ejrf_register_payment(self, move_id, amount, journal_id):
        result = super().ejrf_register_payment(move_id, amount, journal_id)
        move = self.browse(int(move_id))
        recipient = move.partner_id.email if move.partner_id else False
        if recipient:
            locale = move.partner_id.lang if move.partner_id.lang in ("es_ES", "en_US") else "es_ES"
            self.env["ejrf.notification.outbox"].sudo().ejrf_enqueue(
                "PAYMENT_REGISTERED", recipient,
                {"customer_name": move.partner_id.name, "business_name": move.company_id.name,
                 "document_number": move.name, "amount": amount,
                 "portal_url": move.get_base_url() + "/my/invoices/" + str(move.id)},
                locale=locale,
                idempotency_key="{}:PAYMENT_REGISTERED:{}:{}".format(self.env.cr.dbname, move.id, amount),
            )
        return result


class EjrfNotificationPartner(models.Model):
    _inherit = "res.partner"

    @api.model
    def ejrf_create_portal_invitation(self, partner_id):
        if not self.env.user.has_group("ejrf_commerce.group_ejrf_administrator") and not self.env.user.has_group("base.group_system"):
            raise ValidationError("Only a business administrator or platform operator can invite a Portal customer.")
        partner = self.browse(int(partner_id)).exists()
        if not partner or not partner.email:
            raise ValidationError("Select a customer with a valid email address.")
        partner.sudo().signup_prepare(signup_type="signup")
        url = partner.sudo()._get_signup_url()
        locale = partner.lang if partner.lang in ("es_ES", "en_US") else "es_ES"
        return self.env["ejrf.notification.outbox"].sudo().ejrf_enqueue(
            "PORTAL_INVITATION", partner.email,
            {"customer_name": partner.name, "business_name": self.env.company.name,
             "portal_url": url or "", "locale": locale},
            locale=locale,
            idempotency_key="{}:PORTAL_INVITATION:{}".format(self.env.cr.dbname, partner.id),
        )
