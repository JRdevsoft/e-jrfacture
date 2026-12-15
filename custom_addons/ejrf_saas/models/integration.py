from odoo import api, models
from odoo.exceptions import ValidationError

from .access import _INTERNAL


class ResCompany(models.Model):
    _inherit = "res.company"

    @api.model
    def ejrf_get_onboarding_state(self):
        result = super().ejrf_get_onboarding_state()
        result["saas_access"] = self.env["ejrf.saas.access"].ejrf_get_access_status()
        return result

    @api.model
    def ejrf_save_onboarding(self, values):
        self.env["ejrf.saas.access"]._check_operation()
        return super().ejrf_save_onboarding(values)


class Website(models.Model):
    _inherit = "website"

    @api.model
    def ejrf_provision_business(self, values):
        self.env["ejrf.saas.access"]._operator()
        if not isinstance(values, dict):
            raise ValidationError(self.env._("Check the initial business details."))
        values = dict(values)
        access_type = values.pop("access_type", "active")  # Compatibility for the approved 08.1 operator tool.
        start, end = values.pop("trial_start", None), values.pop("trial_end", None)
        if access_type not in ("trial", "active"):
            raise ValidationError(self.env._("Choose Trial or Active customer."))
        if access_type == "active" and (start or end):
            raise ValidationError(self.env._("Active customers do not require trial dates."))
        result = super().ejrf_provision_business(values)
        Access = self.env["ejrf.saas.access"]
        args = {"trial_start": start, "trial_end": end} if access_type == "trial" else {}
        Access.ejrf_change_access("trial" if access_type == "trial" else "activate", args)
        Access._current().with_context(_ejrf_saas_internal=_INTERNAL).write({"owner_id": result["owner_id"]})
        result["commercial_access"] = Access.ejrf_get_access_status()
        return result


class SaleOrder(models.Model):
    _inherit = "sale.order"

    @api.model
    def ejrf_create_document(self, values):
        self.env["ejrf.saas.access"]._check_operation()
        return super().ejrf_create_document(values)

    @api.model
    def ejrf_create_public_request(self, values):
        self.env["ejrf.saas.access"]._check_operation(public=True)
        return super().ejrf_create_public_request(values)

    @api.model
    def ejrf_invoice_sale(self, order_id):
        self.env["ejrf.saas.access"]._check_operation()
        return super().ejrf_invoice_sale(order_id)


class AccountMove(models.Model):
    _inherit = "account.move"

    @api.model
    def ejrf_register_payment(self, *args, **kwargs):
        self.env["ejrf.saas.access"]._check_operation()
        return super().ejrf_register_payment(*args, **kwargs)


class PaymentRegister(models.TransientModel):
    _inherit = "account.payment.register"

    def action_create_payments(self):
        self.env["ejrf.saas.access"]._check_operation()
        return super().action_create_payments()


class ResUsers(models.Model):
    _inherit = "res.users"

    @api.model
    def ejrf_create_employee(self, values):
        self.env["ejrf.saas.access"]._check_operation()
        return super().ejrf_create_employee(values)
