import math

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError


class EjrfAccountMoveCommerce(models.Model):
    _inherit = "account.move"

    def ejrf_serialize(self):
        self.ensure_one()
        payment_labels = {
            "not_paid": _("Pendiente"),
            "in_payment": _("En proceso de cobro"),
            "partial": _("Parcialmente cobrada"),
            "paid": _("Cobrada"),
            "reversed": _("Cancelada"),
            "invoicing_legacy": _("Pendiente"),
        }
        today = fields.Date.today()
        due = self.invoice_date_due
        overdue = bool(due and due < today and self.payment_state not in ("paid", "reversed"))
        residual = max(float(self.amount_residual or 0), 0)
        paid = max(float(self.amount_total - self.amount_residual), 0)
        return {
            "id": self.id,
            "name": self.name,
            "partner_id": self.partner_id.id,
            "partner_name": self.partner_id.name,
            "date": fields.Date.to_string(self.invoice_date),
            "due_date": fields.Date.to_string(due) if due else False,
            "overdue": overdue,
            "state": self.state,
            "payment_state": self.payment_state,
            "payment_state_label": payment_labels.get(self.payment_state, self.payment_state),
            "currency": self.currency_id.name,
            "symbol": self.currency_id.symbol,
            "total": float(self.amount_total),
            "paid": paid,
            "pending": residual,
            "lines": [{
                "id": line.id,
                "name": line.name or line.product_id.name or "",
                "quantity": line.quantity,
                "price": line.price_unit,
                "subtotal": line.price_subtotal,
            } for line in self.invoice_line_ids],
        }

    @api.model
    def ejrf_payment_methods(self):
        if not self.has_access("read"):
            raise AccessError(_("No tienes permiso para consultar cobros."))
        journals = self.env["account.journal"].search([
            ("company_id", "=", self.env.company.id),
            ("type", "in", ["cash", "bank"]),
            ("active", "=", True),
        ], order="name asc")
        return [{
            "id": journal.id,
            "name": journal.name,
            "type": journal.type,
        } for journal in journals]

    @api.model
    def ejrf_register_payment(self, move_id, amount, journal_id):
        move = self.browse(int(move_id))
        if not move.exists():
            raise ValidationError(_("La factura no existe."))
        move.check_access("write")
        self.env["account.payment.register"].check_access("create")
        if not move.try_lock_for_update():
            raise ValidationError(_("La factura se está cobrando. Inténtalo nuevamente."))
        move.invalidate_recordset()
        if move.company_id != self.env.company:
            raise ValidationError(_("No puedes cobrar una factura de otra compañía."))
        if move.move_type != "out_invoice":
            raise ValidationError(_("Solo puedes cobrar facturas de venta."))
        if move.state != "posted":
            raise ValidationError(_("Confirma la factura antes de registrar el cobro."))
        if move.payment_state in ("paid", "reversed"):
            raise ValidationError(_("Esta factura ya está cobrada."))
        try:
            payment_amount = float(amount)
        except (TypeError, ValueError):
            raise ValidationError(_("El monto del pago debe ser válido."))
        residual = float(move.amount_residual or 0)
        if not math.isfinite(payment_amount) or payment_amount <= 0:
            raise ValidationError(_("El monto del pago debe ser mayor que cero."))
        if payment_amount > residual + 0.0001:
            raise ValidationError(_("El monto del pago no puede superar el saldo pendiente."))
        journal = self.env["account.journal"].browse(int(journal_id))
        if not journal.exists():
            raise ValidationError(_("Selecciona un método de cobro disponible."))
        journal.check_access("read")
        if journal.company_id != self.env.company:
            raise ValidationError(_("Selecciona un método de cobro de la compañía activa."))
        if journal.type not in ("cash", "bank"):
            raise ValidationError(_("Selecciona efectivo o una cuenta bancaria configurada."))
        try:
            wizard = self.env["account.payment.register"].with_context(
                active_model="account.move",
                active_ids=move.ids,
            ).create({
                "journal_id": journal.id,
                "amount": payment_amount,
                "payment_date": fields.Date.context_today(self.with_context(tz=self.env.context.get("tz") or self.env.user.tz or "America/Santo_Domingo")),
            })
            wizard.action_create_payments()
        except AccessError:
            raise
        except Exception as error:
            raise ValidationError(_("No pudimos registrar el cobro. Revisa el monto y el método seleccionado.")) from error
        move.invalidate_recordset()
        return move.ejrf_serialize()

    @api.model
    def ejrf_receivables(self, filter_key="all", limit=100):
        if not self.has_access("read"):
            raise AccessError(_("No tienes permiso para consultar cuentas por cobrar."))
        company = self.env.company
        domain = [
            ("company_id", "=", company.id),
            ("move_type", "=", "out_invoice"),
            ("state", "=", "posted"),
        ]
        today = fields.Date.today()
        if filter_key in ("all", "pending"):
            domain.append(("payment_state", "not in", ["paid", "reversed"]))
        elif filter_key == "partial":
            domain.append(("payment_state", "=", "partial"))
        elif filter_key == "overdue":
            domain.extend([
                ("payment_state", "not in", ["paid", "reversed"]),
                ("invoice_date_due", "<", today),
            ])
        moves = self.search(domain, limit=min(max(int(limit), 1), 200), order="invoice_date desc")
        return [move.ejrf_serialize() for move in moves]
