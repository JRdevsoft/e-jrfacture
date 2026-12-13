import base64
import io

import qrcode

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError


ECF_TYPES = [
    ("31", "31 - Factura de Crédito Fiscal Electrónica"),
    ("32", "32 - Factura de Consumo Electrónica"),
    ("33", "33 - Nota de Débito Electrónica"),
    ("34", "34 - Nota de Crédito Electrónica"),
    ("41", "41 - Comprobante Electrónico de Compras"),
    ("43", "43 - Comprobante Electrónico para Gastos Menores"),
    ("44", "44 - Comprobante Electrónico para Regímenes Especiales"),
    ("45", "45 - Comprobante Electrónico Gubernamental"),
    ("46", "46 - Comprobante Electrónico para Exportaciones"),
    ("47", "47 - Comprobante Electrónico para Pagos al Exterior"),
]

# An object identity cannot be supplied by a JSON/RPC caller.
_FISCAL_RESULT_TOKEN = object()


class ResCompany(models.Model):
    _inherit = "res.company"

    ejrf_ecf_rnc = fields.Char(string="RNC emisor", size=11)
    ejrf_ecf_environment = fields.Selection(
        [
            ("mock", "MOCK / desarrollo"),
            ("precert", "PRE-CERTIFICACIÓN"),
            ("cert", "CERTIFICACIÓN"),
            ("prod", "PRODUCCIÓN"),
        ],
        string="Ambiente fiscal",
        default="mock",
        required=True,
    )
    ejrf_ecf_enabled = fields.Boolean(string="Facturación electrónica habilitada", default=False)
    ejrf_ecf_signer = fields.Selection(
        [
            ("mock", "Firma QA local"),
            ("remote", "Firma remota autorizada"),
            ("none", "Sin certificado"),
        ],
        string="Proveedor de firma",
        default="none",
        required=True,
    )


class AccountMove(models.Model):
    _inherit = "account.move"

    ejrf_ecf_type = fields.Selection(ECF_TYPES, string="Tipo e-CF")
    ejrf_encf = fields.Char(string="e-NCF", size=30, copy=False)
    ejrf_ecf_environment = fields.Selection(
        [
            ("mock", "MOCK / desarrollo"),
            ("precert", "PRE-CERTIFICACIÓN"),
            ("cert", "CERTIFICACIÓN"),
            ("prod", "PRODUCCIÓN"),
        ],
        string="Ambiente fiscal",
        default="mock",
        copy=False,
    )
    ejrf_ecf_state = fields.Selection(
        [
            ("draft", "Pendiente de preparar"),
            ("validation", "Validación local"),
            ("ready", "Listo para enviar"),
            ("sent", "Enviado"),
            ("processing", "Procesando"),
            ("accepted", "Aceptado por DGII"),
            ("conditional", "Aceptado condicionalmente"),
            ("rejected", "Requiere corrección"),
            ("mock_rejected", "Rechazo MOCK"),
            ("contingency", "Contingencia"),
        ],
        string="Estado electrónico",
        default="draft",
        copy=False,
        required=True,
    )
    ejrf_ecf_track_id = fields.Char(string="TrackID", copy=False)
    ejrf_ecf_generated_at = fields.Datetime(string="Generado", copy=False)
    ejrf_ecf_signed_at = fields.Datetime(string="Firmado", copy=False)
    ejrf_ecf_sent_at = fields.Datetime(string="Enviado", copy=False)
    ejrf_ecf_security_code = fields.Char(string="Código de seguridad", copy=False)
    ejrf_ecf_xml = fields.Text(string="XML generado", copy=False, groups="ejrf_ecf.group_ecf_billing")
    ejrf_ecf_signed_xml = fields.Text(string="XML firmado", copy=False, groups="ejrf_ecf.group_ecf_billing")
    ejrf_ecf_response = fields.Text(string="Respuesta fiscal", copy=False, groups="ejrf_ecf.group_ecf_billing")
    ejrf_ecf_error = fields.Text(string="Error técnico", copy=False)
    ejrf_ecf_hash = fields.Char(string="Hash", size=64, copy=False)
    ejrf_ecf_retry_count = fields.Integer(string="Reintentos", default=0, copy=False)
    ejrf_ecf_mock_scenario = fields.Selection(
        [
            ("accept", "Aceptación MOCK"),
            ("conditional", "Aceptación condicional MOCK"),
            ("reject", "Rechazo QA MOCK"),
        ],
        string="Escenario QA",
        default="accept",
        copy=False,
    )
    ejrf_ecf_contingency_cause = fields.Char(string="Causa de contingencia", copy=False)
    ejrf_ecf_contingency_start = fields.Datetime(string="Inicio contingencia", copy=False)
    ejrf_ecf_contingency_end = fields.Datetime(string="Fin contingencia", copy=False)

    def write(self, values):
        protected = set(values) & {
            "ejrf_encf", "ejrf_ecf_environment", "ejrf_ecf_state", "ejrf_ecf_track_id",
            "ejrf_ecf_generated_at", "ejrf_ecf_signed_at", "ejrf_ecf_sent_at",
            "ejrf_ecf_security_code", "ejrf_ecf_xml", "ejrf_ecf_signed_xml",
            "ejrf_ecf_response", "ejrf_ecf_error", "ejrf_ecf_hash", "ejrf_ecf_retry_count",
        }
        if protected and not self.env.su and self.env.context.get("_ejrf_fiscal_result") is not _FISCAL_RESULT_TOKEN:
            raise AccessError(_("El estado electrónico solo puede cambiar mediante las acciones autorizadas."))
        return super().write(values)

    @api.model_create_multi
    def create(self, values_list):
        if not self.env.su:
            for values in values_list:
                if any(values.get(key) for key in ("ejrf_ecf_xml", "ejrf_ecf_signed_xml", "ejrf_ecf_track_id", "ejrf_encf")) or values.get("ejrf_ecf_state", "draft") != "draft":
                    raise AccessError(_("Prepara el comprobante con las acciones autorizadas después de crear la factura."))
        return super().create(values_list)

    def _ejrf_write_result(self, values):
        return self.with_context(_ejrf_fiscal_result=_FISCAL_RESULT_TOKEN).write(values)

    def _ejrf_check_ecf_permission(self, admin=False):
        if any(move.company_id != self.env.company for move in self):
            raise ValidationError(_("Selecciona un documento de la compañía activa."))
        if self and not self.try_lock_for_update():
            raise ValidationError(_("El comprobante se está procesando. Inténtalo nuevamente."))
        if not self.env.su:
            group = "ejrf_ecf.group_ecf_admin" if admin else "ejrf_ecf.group_ecf_billing"
            if not self.env.user.has_group(group):
                raise AccessError(_("No tienes permiso para operar la facturación electrónica."))

    def ejrf_get_ecf_data(self):
        self.ensure_one()
        self.check_access("read")
        return {
            "id": self.id,
            "type": self.ejrf_ecf_type,
            "type_label": dict(ECF_TYPES).get(self.ejrf_ecf_type, ""),
            "encf": self.ejrf_encf,
            "environment": self.ejrf_ecf_environment,
            "state": self.ejrf_ecf_state,
            "track_id": self.ejrf_ecf_track_id,
            "security_code": self.ejrf_ecf_security_code,
            "error": self.ejrf_ecf_error,
            "sent_at": fields.Datetime.to_string(self.ejrf_ecf_sent_at) if self.ejrf_ecf_sent_at else False,
            "mock": self.ejrf_ecf_environment == "mock",
        }

    def ejrf_qr_data_uri(self):
        self.ensure_one()
        self.check_access("read")
        payload = "e-JRfacture-MOCK|%s|%s" % (
            self.ejrf_encf or "PENDING",
            self.ejrf_ecf_track_id or "NO_TRACKID",
        )
        image = qrcode.make(payload)
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")

    @api.model
    def ejrf_ecf_dashboard(self):
        company = self.env.company
        domain = [("company_id", "=", company.id)]
        if not self.has_access("read"):
            raise AccessError(_("No tienes permiso para consultar facturación electrónica."))
        return {
            "pending": self.search_count(domain + [("ejrf_ecf_state", "=", "draft")]),
            "processing": self.search_count(domain + [("ejrf_ecf_state", "=", "processing")]),
            "accepted": self.search_count(domain + [("ejrf_ecf_state", "=", "accepted")]),
            "conditional": self.search_count(domain + [("ejrf_ecf_state", "=", "conditional")]),
            "rejected": self.search_count(domain + [("ejrf_ecf_state", "in", ["rejected", "mock_rejected"])]),
            "mock": company.ejrf_ecf_environment == "mock",
        }

    @api.model
    def ejrf_prepare_electronic(self, move_id):
        move = self.browse(int(move_id))
        if not move.exists():
            raise ValidationError(_("La factura no existe."))
        move.check_access("write")
        move._ejrf_check_ecf_permission()
        if move.move_type != "out_invoice":
            raise ValidationError(_("Solo las facturas de venta pueden prepararse como e-CF."))
        if move.state != "posted":
            raise ValidationError(_("Publica la factura antes de preparar el comprobante electrónico."))
        if move.ejrf_ecf_state in ("sent", "processing", "accepted", "conditional"):
            raise ValidationError(_("Este comprobante ya fue enviado y no puede prepararse nuevamente."))
        if not move.ejrf_ecf_type:
            raise ValidationError(_("Selecciona el tipo de comprobante electrónico."))

        company = move.company_id
        if company.ejrf_ecf_environment == "mock":
            if company.ejrf_ecf_signer not in ("mock", "none"):
                raise ValidationError(_("El modo MOCK debe usar el proveedor de firma QA local."))
            if not move.partner_id:
                raise ValidationError(_("Falta el receptor fiscal de la factura."))
            result = self.env["ejrf_ecf.ecf_builder"].build(move)
            validation = self.env["ejrf_ecf.ecf_validator"].validate(
                result["xml"], move.ejrf_ecf_type, environment="mock"
            )
            signed = self.env["ejrf_ecf.qa_signer"].sign(result["xml"])
            move._ejrf_write_result({
                "ejrf_ecf_environment": "mock",
                "ejrf_ecf_xml": result["xml"],
                "ejrf_ecf_signed_xml": signed["xml"],
                "ejrf_ecf_security_code": signed["security_code"],
                "ejrf_ecf_hash": signed["hash"],
                "ejrf_encf": result["encf"],
                "ejrf_ecf_generated_at": fields.Datetime.now(),
                "ejrf_ecf_signed_at": fields.Datetime.now(),
                "ejrf_ecf_state": "ready",
                "ejrf_ecf_error": False,
            })
            return move.ejrf_get_ecf_data()

        raise ValidationError(
            _("La generación fiscal real está bloqueada hasta cargar los XSD oficiales y configurar el ambiente autorizado.")
        )

    @api.model
    def ejrf_send_mock(self, move_id):
        move = self.browse(int(move_id))
        if not move.exists():
            raise ValidationError(_("La factura no existe."))
        move.check_access("write")
        move._ejrf_check_ecf_permission()
        if move.ejrf_ecf_environment != "mock":
            raise ValidationError(_("El envío MOCK solo está disponible en ambiente MOCK."))
        if not move.ejrf_ecf_signed_xml:
            raise ValidationError(_("Prepara primero el comprobante electrónico."))
        if move.ejrf_ecf_state in ("sent", "processing", "accepted", "conditional"):
            raise ValidationError(_("Este comprobante ya fue enviado."))
        client = self.env["ejrf_ecf.dgii_client"].mock()
        response = client.send(move)
        move._ejrf_write_result({
            "ejrf_ecf_track_id": response["track_id"],
            "ejrf_ecf_sent_at": fields.Datetime.now(),
            "ejrf_ecf_state": "processing",
            "ejrf_ecf_response": response["message"],
            "ejrf_ecf_retry_count": move.ejrf_ecf_retry_count,
        })
        return move.ejrf_get_ecf_data()

    def ejrf_prepare_electronic_action(self):
        self.ensure_one()
        return self.ejrf_prepare_electronic(self.id)

    def ejrf_send_mock_action(self):
        self.ensure_one()
        return self.ejrf_send_mock(self.id)

    def ejrf_query_mock_action(self):
        self.ensure_one()
        return self.ejrf_query_mock(self.id)

    @api.model
    def ejrf_query_mock(self, move_id):
        move = self.browse(int(move_id))
        if not move.exists():
            raise ValidationError(_("La factura no existe."))
        move.check_access("read")
        move._ejrf_check_ecf_permission()
        if move.ejrf_ecf_environment != "mock":
            raise ValidationError(_("La consulta MOCK solo está disponible en ambiente MOCK."))
        if not move.ejrf_ecf_track_id:
            raise ValidationError(_("Este comprobante aún no tiene TrackID MOCK."))
        client = self.env["ejrf_ecf.dgii_client"].mock()
        result = client.status(move)
        move._ejrf_write_result({
            "ejrf_ecf_state": result["state"],
            "ejrf_ecf_response": result["message"],
            "ejrf_ecf_error": result.get("error"),
        })
        return move.ejrf_get_ecf_data()
