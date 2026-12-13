from datetime import timedelta

from odoo import fields


def create_confirmation(env, conversation_id, tool_name, arguments, summary):
    Confirmation = env["ejrf.ai.confirmation"].sudo()
    return Confirmation.create({
        "token": env["ejrf.ai.confirmation"].create_token(),
        "user_id": env.user.id,
        "company_id": env.company.id,
        "conversation_id": conversation_id,
        "tool_name": tool_name,
        "arguments": arguments,
        "summary": summary,
        "expires_at": fields.Datetime.now() + timedelta(minutes=10),
    })
