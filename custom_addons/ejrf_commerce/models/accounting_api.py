import math

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError


class EjrfAccountMoveCommerce(models.Model):
    _inherit = "account.move"

    def ejrf_serialize(self):
        self.ensure_one()
        payment_labels = {
            "not_paid": _("Pending"),
            "in_payment": _("Payment in progress"),
            "partial": _("Partially paid"),
            "paid": _("Paid"),
            "reversed": _("Canceled"),
            "invoicing_legacy": _("Pending"),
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
            raise AccessError(_("You do not have permission to view collections."))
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
            raise ValidationError(_("This invoice does not exist."))
        move.check_access("write")
        self.env["account.payment.register"].check_access("create")
        if not move.try_lock_for_update():
            raise ValidationError(_("A payment is being recorded for this invoice. Try again."))
        move.invalidate_recordset()
        if move.company_id != self.env.company:
            raise ValidationError(_("You cannot collect payment for another company's invoice."))
        if move.move_type != "out_invoice":
            raise ValidationError(_("You can only collect payments on sales invoices."))
        if move.state != "posted":
            raise ValidationError(_("Confirm the invoice before recording a payment."))
        if move.payment_state in ("paid", "reversed"):
            raise ValidationError(_("This invoice is already paid."))
        try:
            payment_amount = float(amount)
        except (TypeError, ValueError):
            raise ValidationError(_("Enter a valid payment amount."))
        residual = float(move.amount_residual or 0)
        if not math.isfinite(payment_amount) or payment_amount <= 0:
            raise ValidationError(_("The payment amount must be greater than zero."))
        if payment_amount > residual + 0.0001:
            raise ValidationError(_("The payment cannot exceed the outstanding balance."))
        journal = self.env["account.journal"].browse(int(journal_id))
        if not journal.exists():
            raise ValidationError(_("Select an available payment method."))
        journal.check_access("read")
        if journal.company_id != self.env.company:
            raise ValidationError(_("Select a payment method from the active company."))
        if journal.type not in ("cash", "bank"):
            raise ValidationError(_("Select cash or a configured bank account."))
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
            raise ValidationError(_("Could not record payment. Check the amount and payment method.")) from error
        move.invalidate_recordset()
        return move.ejrf_serialize()

    @api.model
    def ejrf_receivables(self, filter_key="all", limit=100):
        if not self.has_access("read"):
            raise AccessError(_("You do not have permission to view outstanding balances."))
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
