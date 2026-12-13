from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    ejrf_ai_enabled = fields.Boolean(default=False)
    ejrf_ai_provider = fields.Selection([
        ("mock", "Mock local"),
        ("external", "Proveedor externo"),
    ], default="mock")
    ejrf_ai_model = fields.Char(default="mock-deterministic")
    ejrf_ai_requests_per_minute = fields.Integer(default=20)
    ejrf_ai_requests_per_day = fields.Integer(default=200)
    ejrf_ai_max_message_length = fields.Integer(default=1000)
