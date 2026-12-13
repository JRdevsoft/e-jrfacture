from odoo import http
from odoo.http import request


class EjrfAIController(http.Controller):
    @http.route("/ejrf_ai/status", type="jsonrpc", auth="user", methods=["POST"], csrf=True)
    def status(self, **kwargs):
        company = request.env.company
        if not company.ejrf_ai_enabled:
            return {"status": "NOT_CONFIGURED", "provider": company.ejrf_ai_provider}
        return {
            "status": "MOCK" if company.ejrf_ai_provider == "mock" else "NOT_CONFIGURED",
            "provider": company.ejrf_ai_provider,
        }

    @http.route("/ejrf_ai/chat", type="jsonrpc", auth="user", methods=["POST"], csrf=True)
    def chat(self, **kwargs):
        payload = request.jsonrequest or {}
        result = request.env["ejrf.ai.assistant"].chat(
            payload.get("message"),
            payload.get("conversation_id"),
            payload.get("context") or {},
        )
        return result

    @http.route("/ejrf_ai/confirm", type="jsonrpc", auth="user", methods=["POST"], csrf=True)
    def confirm(self, **kwargs):
        payload = request.jsonrequest or {}
        return request.env["ejrf.ai.assistant"].confirm(payload.get("token"))
