"""Commercial gates at native ORM boundaries, including sudo/public/AI paths."""
from odoo import api, models


class CommercialGuard(models.AbstractModel):
    _name = "ejrf.saas.guarded"
    _description = "Commercial access enforcement"
    _saas_read_metadata = frozenset()

    @api.model_create_multi
    def create(self, values_list):
        self.env["ejrf.saas.access"]._check_operation()
        return super().create(values_list)

    def _saas_allow_metadata(self, values):
        return not (set(values) - self._saas_read_metadata)

    def write(self, values):
        if self and not self._saas_allow_metadata(values):
            self.env["ejrf.saas.access"]._check_operation()
        return super().write(values)

    def unlink(self):
        if self:
            self.env["ejrf.saas.access"]._check_operation()
        return super().unlink()


class SaleOrder(models.Model):
    _name = "sale.order"
    _inherit = ["sale.order", "ejrf.saas.guarded"]
    # Native Portal links/reading can generate a token; commercial fields cannot.
    _saas_read_metadata = frozenset({"access_token", "message_main_attachment_id"})


class SaleOrderLine(models.Model):
    _name = "sale.order.line"
    _inherit = ["sale.order.line", "ejrf.saas.guarded"]


class AccountMove(models.Model):
    _name = "account.move"
    _inherit = ["account.move", "ejrf.saas.guarded"]
    # Native Odoo also flushes these presentation/synchronization flags while
    # rendering an existing invoice. None changes its lines, amounts or state.
    _saas_read_metadata = frozenset({"access_token", "message_main_attachment_id", "is_manually_modified", "needed_terms_dirty"})


class AccountMoveLine(models.Model):
    _name = "account.move.line"
    _inherit = ["account.move.line", "ejrf.saas.guarded"]
    _saas_read_metadata = frozenset({"discount_allocation_dirty", "epd_dirty"})


class AccountPayment(models.Model):
    _name = "account.payment"
    _inherit = ["account.payment", "ejrf.saas.guarded"]


class AccountPartialReconcile(models.Model):
    _name = "account.partial.reconcile"
    _inherit = ["account.partial.reconcile", "ejrf.saas.guarded"]


class AccountFullReconcile(models.Model):
    _name = "account.full.reconcile"
    _inherit = ["account.full.reconcile", "ejrf.saas.guarded"]


class PaymentTransaction(models.Model):
    _name = "payment.transaction"
    _inherit = ["payment.transaction", "ejrf.saas.guarded"]


class ProductTemplate(models.Model):
    _name = "product.template"
    _inherit = ["product.template", "ejrf.saas.guarded"]


class ProductProduct(models.Model):
    _name = "product.product"
    _inherit = ["product.product", "ejrf.saas.guarded"]


class ResPartner(models.Model):
    _name = "res.partner"
    _inherit = ["res.partner", "ejrf.saas.guarded"]

    def _saas_allow_metadata(self, values):
        own_account_fields = {"name", "email", "phone", "mobile", "lang", "tz"}
        return (self == self.env.user.partner_id and not (set(values) - own_account_fields)) or super()._saas_allow_metadata(values)


