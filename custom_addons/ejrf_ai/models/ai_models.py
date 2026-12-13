import secrets
from datetime import timedelta

from odoo import fields, models
from odoo import api
from odoo.exceptions import AccessError, ValidationError
from odoo.tools import html_escape

from ..services.ai_provider import MockAIProvider
from ..services.tool_registry import TOOLS
from ..services.tool_executor import provider_for, execute_tool, audit, prepare_confirmation
from ..services.confirmation import create_confirmation


class EjrfAIAudit(models.Model):
    _name = "ejrf.ai.audit"
    _description = "e-JRfacture AI audit"
    _order = "create_date desc"

    user_id = fields.Many2one("res.users", required=True, readonly=True)
    company_id = fields.Many2one("res.company", required=True, readonly=True)
    conversation_id = fields.Char(readonly=True)
    tool_name = fields.Char(readonly=True)
    intent_summary = fields.Char(readonly=True)
    arguments_sanitized = fields.Json(readonly=True)
    record_reference = fields.Char(readonly=True)
    result = fields.Json(readonly=True)
    confirmation_token = fields.Char(readonly=True)
    state = fields.Selection([
        ("executed", "Ejecutada"),
        ("pending", "Pendiente"),
        ("denied", "Denegada"),
        ("failed", "Fallida"),
    ], required=True, readonly=True)


class EjrfAIConfirmation(models.Model):
    _name = "ejrf.ai.confirmation"
    _description = "e-JRfacture AI confirmation"

    token = fields.Char(required=True, readonly=True, index=True)
    user_id = fields.Many2one("res.users", required=True, readonly=True)
    company_id = fields.Many2one("res.company", required=True, readonly=True)
    conversation_id = fields.Char(required=True, readonly=True)
    tool_name = fields.Char(required=True, readonly=True)
    arguments = fields.Json(required=True, readonly=True)
    summary = fields.Json(readonly=True)
    expires_at = fields.Datetime(required=True, readonly=True)
    state = fields.Selection([
        ("pending", "Pendiente"),
        ("executed", "Ejecutada"),
        ("cancelled", "Cancelada"),
        ("expired", "Expirada"),
    ], default="pending", required=True)

    @classmethod
    def create_token(cls):
        return secrets.token_urlsafe(32)


class EjrfAIAssistant(models.AbstractModel):
    _name = "ejrf.ai.assistant"
    _description = "e-JRfacture permission-aware AI assistant"

    def _check_enabled(self):
        if not self.env.user.has_group("base.group_user"):
            raise AccessError("El asistente solo está disponible para el personal del negocio.")
        if not self.env.company.ejrf_ai_enabled:
            raise ValidationError("El asistente está deshabilitado.")

    def _conversation_id(self, conversation_id):
        return (conversation_id or "").strip()[:80] or secrets.token_urlsafe(16)

    def _screen_context(self, context):
        if not isinstance(context, dict):
            return {}
        model = context.get("record_model")
        record_id = int(context.get("record_id") or 0)
        if model not in ("sale.order", "account.move", "res.partner", "product.template"):
            return {}
        record = self.env[model].browse(record_id)
        if not record.exists():
            return {}
        record.check_access("read")
        if getattr(record, "company_id", self.env.company) and record.company_id != self.env.company:
            raise ValidationError("El registro pertenece a otra compañía.")
        return {"record_model": model, "record_id": record.id}

    @api.model
    def chat(self, message, conversation_id=False, context=None):
        if not self.env.user.has_group("base.group_user"):
            raise AccessError("El asistente solo está disponible para el personal del negocio.")
        if not self.env.company.ejrf_ai_enabled:
            return {"status": "NOT_CONFIGURED", "reply": "El asistente no está configurado."}
        if not isinstance(message, str):
            raise ValidationError("Escribe un mensaje válido.")
        text = message.strip()
        if len(text) > min(max(int(self.env.company.ejrf_ai_max_message_length or 1000), 1), 5000):
            raise ValidationError("El mensaje supera el tamaño permitido.")
        conversation = self._conversation_id(conversation_id)
        now = fields.Datetime.now()
        scope = [("user_id", "=", self.env.uid), ("company_id", "=", self.env.company.id)]
        Audit = self.env["ejrf.ai.audit"].sudo()
        for window, maximum in ((timedelta(minutes=1), self.env.company.ejrf_ai_requests_per_minute),
                                (timedelta(days=1), self.env.company.ejrf_ai_requests_per_day)):
            if Audit.search_count(scope + [("create_date", ">=", now - window)]) >= max(maximum, 1):
                return {"status": "RATE_LIMITED", "reply": "Alcanzaste el límite de consultas. Inténtalo más tarde."}
        screen_context = self._screen_context(context)
        provider = provider_for(self.env)
        try:
            parsed = provider.interpret(text, screen_context)
        except Exception as error:
            audit(self.env, conversation, text[:255], "", {}, "", {"error": "provider_failure"}, "failed")
            return {"status": "PROVIDER_UNAVAILABLE", "reply": "El asistente no está disponible en este momento.", "conversation_id": conversation}

        tool_name = parsed.get("tool")
        arguments = parsed.get("arguments") or {}
        if not tool_name:
            audit(self.env, conversation, text[:255], "", {}, "", {"reply": parsed.get("reply", "")}, "executed")
            return {"status": provider.get_status(), "reply": html_escape(parsed.get("reply", "")), "conversation_id": conversation}
        if tool_name not in TOOLS:
            audit(self.env, conversation, text[:255], tool_name, arguments, "", {"denied": "tool_not_registered"}, "denied")
            return {"status": "DENIED", "reply": "No puedo ejecutar esa operación.", "conversation_id": conversation}

        sensitivity = TOOLS[tool_name]["sensitivity"]
        permission = TOOLS[tool_name]["permission"]
        model_name, operation = permission.split(":")
        model = self.env[model_name]
        if operation == "read":
            permitted = model.has_access("read")
        else:
            permitted = model.has_access(operation)
        if not permitted:
            audit(self.env, conversation, text[:255], tool_name, arguments, "", {"denied": "permission"}, "denied")
            return {"status": "DENIED", "reply": "Tu perfil no permite esta operación.", "conversation_id": conversation}
        if sensitivity >= 2:
            try:
                arguments, summary = prepare_confirmation(self.env, tool_name, arguments)
            except (AccessError, ValidationError) as error:
                audit(self.env, conversation, "Solicitud de acción", tool_name, {}, "", {"denied": True}, "denied")
                return {"status": "DENIED", "reply": str(error), "conversation_id": conversation}
            confirmation = create_confirmation(
                self.env,
                conversation,
                tool_name,
                arguments,
                summary,
            )
            audit(
                self.env, conversation, text[:255], tool_name, arguments, "",
                {"pending": True, "summary": confirmation.summary}, "pending", confirmation.token
            )
            return {
                "status": "CONFIRMATION_REQUIRED",
                "reply": "Primero revisa la operación antes de confirmar.",
                "confirmation": {
                    "token": confirmation.token,
                    "title": summary["title"],
                    "summary": confirmation.summary,
                    "expires_at": fields.Datetime.to_string(confirmation.expires_at),
                },
                "conversation_id": conversation,
            }

        try:
            with self.env.cr.savepoint():
                result = execute_tool(self.env, tool_name, arguments)
            audit(self.env, conversation, text[:255], tool_name, arguments, "", result, "executed")
            return {
                "status": "OK",
                "reply": parsed.get("reply", ""),
                "result": result,
                "conversation_id": conversation,
            }
        except (AccessError, ValidationError) as error:
            audit(self.env, conversation, text[:255], tool_name, arguments, "", {"denied": str(error)}, "denied")
            return {"status": "DENIED", "reply": str(error), "conversation_id": conversation}
        except Exception:
            audit(self.env, conversation, text[:255], tool_name, arguments, "", {"failed": True}, "failed")
            return {"status": "FAILED", "reply": "No pudimos completar la operación.", "conversation_id": conversation}

    @api.model
    def cancel(self, token):
        self._check_enabled()
        if not isinstance(token, str) or not token or len(token) > 128:
            raise ValidationError("Confirmación inválida.")
        confirmation = self.env["ejrf.ai.confirmation"].sudo().search([
            ("token", "=", token), ("user_id", "=", self.env.uid),
            ("company_id", "=", self.env.company.id), ("state", "=", "pending"),
        ], limit=1).try_lock_for_update()
        if confirmation:
            confirmation.state = "cancelled"
        return {"status": "CANCELLED"}

    @api.model
    def confirm(self, token):
        self._check_enabled()
        if not isinstance(token, str) or not token or len(token) > 128:
            raise ValidationError("Confirmación inválida.")
        confirmation = self.env["ejrf.ai.confirmation"].sudo().search([
            ("token", "=", token),
            ("user_id", "=", self.env.user.id),
            ("company_id", "=", self.env.company.id),
        ], limit=1)
        if not confirmation:
            raise ValidationError("La confirmación no existe o pertenece a otra sesión.")
        confirmation = confirmation.try_lock_for_update()
        if not confirmation:
            raise ValidationError("Esta confirmación se está procesando.")
        confirmation.invalidate_recordset()
        if confirmation.state != "pending":
            raise ValidationError("Esta confirmación ya fue utilizada.")
        if confirmation.expires_at < fields.Datetime.now():
            confirmation.state = "expired"
            raise ValidationError("La confirmación expiró.")
        confirmation.state = "executed"
        try:
            with self.env.cr.savepoint():
                result = execute_tool(self.env, confirmation.tool_name, confirmation.arguments)
            audit(
                self.env, confirmation.conversation_id, "Confirmación del usuario",
                confirmation.tool_name, confirmation.arguments, "", result, "executed", confirmation.token
            )
            return {"status": "OK", "result": result}
        except (AccessError, ValidationError) as error:
            audit(
                self.env, confirmation.conversation_id, "Confirmación del usuario",
                confirmation.tool_name, confirmation.arguments, "", {"denied": str(error)}, "denied", confirmation.token
            )
            confirmation.state = "pending"
            raise
        except Exception as error:
            audit(
                self.env, confirmation.conversation_id, "Confirmación del usuario",
                confirmation.tool_name, confirmation.arguments, "", {"failed": True}, "failed", confirmation.token
            )
            confirmation.state = "pending"
            raise ValidationError("No pudimos completar la operación.") from error
