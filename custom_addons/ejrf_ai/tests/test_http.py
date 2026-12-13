import json
import secrets

from odoo import Command
from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestEjrfAIHttp(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.password = secrets.token_urlsafe(24)
        cls.env.company.write({"ejrf_ai_enabled": True, "ejrf_ai_provider": "mock"})
        cls.internal, cls.portal = [cls.env["res.users"].with_context(no_reset_password=True).create({
            "name": "HTTP IA QA M08 %s" % kind, "login": "ai-http-%s-m08@example.test" % kind, "password": cls.password,
            "company_id": cls.env.company.id, "company_ids": [Command.set([cls.env.company.id])],
            "group_ids": [Command.set([cls.env.ref(group).id])],
        }) for kind, group in (("internal", "ejrf_commerce.group_ejrf_administrator"), ("portal", "base.group_portal"))]
        cls.product = cls.env["product.template"].create({"name": "Servicio HTTP IA QA M08", "type": "service", "company_id": cls.env.company.id})

    def test_chat_confirmation_cancel_and_portal_denial(self):
        self.authenticate(self.internal.login, self.password)
        def rpc(route, params):
            response = self.url_open(route, data=json.dumps({"jsonrpc": "2.0", "id": 1, "params": params}), headers={"Content-Type": "application/json"})
            return response.json()
        self.assertEqual(rpc("/ejrf_ai/chat", {"message": "ventas de hoy"})["result"]["status"], "OK")
        pending = rpc("/ejrf_ai/chat", {"message": "publica producto Servicio HTTP IA QA M08"})["result"]
        self.assertEqual(pending["status"], "CONFIRMATION_REQUIRED")
        token = pending["confirmation"]["token"]
        self.assertEqual(rpc("/ejrf_ai/cancel", {"token": token})["result"]["status"], "CANCELLED")
        self.assertIn("error", rpc("/ejrf_ai/confirm", {"token": token}))
        self.assertFalse(self.product.is_published)
        self.authenticate(self.portal.login, self.password)
        self.assertIn("error", rpc("/ejrf_ai/chat", {"message": "ventas de hoy"}))
