import secrets
from datetime import timedelta

from odoo import fields, models
from odoo import api
from odoo.exceptions import AccessError, ValidationError
from odoo.tools import html_escape

from ..services.ai_provider import MockAIProvider
from ..services.tool_registry import TOOLS
from ..services.tool_executor import provider_for, execute_tool, audit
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
        if not self.env.company.ejrf_ai_enabled:
            return {"status": "NOT_CONFIGURED", "reply": "El asistente no está configurado."}
        text = (message or "").strip()
        if len(text) > min(max(int(self.env.company.ejrf_ai_max_message_length or 1000), 1), 5000):
            raise ValidationError("El mensaje supera el tamaño permitido.")
        conversation = self._conversation_id(conversation_id)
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
            confirmation = create_confirmation(
                self.env,
                conversation,
                tool_name,
                arguments,
                {"title": TOOLS[tool_name]["description"], "arguments": arguments},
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
                    "title": TOOLS[tool_name]["description"],
                    "summary": confirmation.summary,
                    "expires_at": fields.Datetime.to_string(confirmation.expires_at),
                },
                "conversation_id": conversation,
            }

        try:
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
    def confirm(self, token):
        if not isinstance(token, str) or not token or len(token) > 128:
            raise ValidationError("Confirmación inválida.")
        confirmation = self.env["ejrf.ai.confirmation"].sudo().search([
            ("token", "=", token),
            ("user_id", "=", self.env.user.id),
            ("company_id", "=", self.env.company.id),
        ], limit=1)
        if not confirmation:
            raise ValidationError("La confirmación no existe o pertenece a otra sesión.")
        if confirmation.state != "pending":
            raise ValidationError("Esta confirmación ya fue utilizada.")
        if confirmation.expires_at < fields.Datetime.now():
            confirmation.state = "expired"
            raise ValidationError("La confirmación expiró.")
        confirmation.state = "executed"
        try:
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
