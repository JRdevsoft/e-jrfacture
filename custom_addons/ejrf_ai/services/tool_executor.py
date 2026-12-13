from odoo.exceptions import AccessError, ValidationError

from .tool_registry import TOOLS
from .ai_provider import MockAIProvider, ExternalAIProvider
from .audit import sanitize_arguments
from .confirmation import create_confirmation


def audit(env, conversation_id, intent, tool_name, arguments, record_reference, result, state, token=False):
    env["ejrf.ai.audit"].sudo().create({
        "user_id": env.user.id,
        "company_id": env.company.id,
        "conversation_id": conversation_id,
        "intent_summary": intent[:255],
        "tool_name": tool_name,
        "arguments_sanitized": sanitize_arguments(arguments),
        "record_reference": record_reference,
        "result": result,
        "confirmation_token": token,
        "state": state,
    })


def provider_for(env):
    company = env.company
    if company.ejrf_ai_enabled and company.ejrf_ai_provider == "external":
        return ExternalAIProvider()
    return MockAIProvider()


def validate_arguments(tool_name, arguments):
    if tool_name not in TOOLS:
        raise ValidationError("Herramienta no registrada.")
    if not isinstance(arguments, dict):
        raise ValidationError("Argumentos inválidos.")
    allowed = set(TOOLS[tool_name]["arguments"])
    unknown = set(arguments) - allowed
    if unknown:
        raise ValidationError("Argumentos no permitidos: %s" % ", ".join(sorted(unknown)))


def execute_tool(env, tool_name, arguments):
    validate_arguments(tool_name, arguments)
    if tool_name == "customer_search":
        return env["res.partner"].ejrf_search_contacts(
            arguments.get("query", ""), min(int(arguments.get("limit", 20)), 50)
        )
    if tool_name == "customer_create":
        name = (arguments.get("name") or "").strip()
        if not name:
            raise ValidationError("Escribe el nombre del cliente.")
        existing = env["res.partner"].ejrf_search_contacts(name, 10)
        exact = [item for item in existing if item["name"].casefold() == name.casefold()]
        if exact:
            return {"duplicate": True, "customer": exact[0]}
        return env["res.partner"].ejrf_create_quick_contact({
            "name": name,
            "phone": arguments.get("phone", ""),
            "email": arguments.get("email", ""),
            "company_type": "company",
        })
    if tool_name == "product_search":
        return env["product.template"].ejrf_search_articles(
            arguments.get("query", ""), min(int(arguments.get("limit", 20)), 50)
        )
    if tool_name == "product_create":
        return env["product.template"].ejrf_create_article({
            "name": arguments.get("name", "").strip(),
            "type": arguments.get("type", "consu"),
            "price": float(arguments.get("price", 0)),
        })
    if tool_name in ("quotation_create", "sale_create"):
        partner_id = int(arguments.get("partner_id") or 0)
        lines = arguments.get("lines") or []
        if arguments.get("quick_qa") or (not partner_id and not lines):
            partner = env["res.partner"].search([
                ("name", "=", "Comercial QA"),
                ("company_id", "=", env.company.id),
            ], limit=1)
            if not partner:
                partner = env["res.partner"].create({
                    "name": "Comercial QA",
                    "is_company": True,
                    "company_id": env.company.id,
                })
            product = env["product.template"].search([
                ("name", "=", "Servicio QA"),
                ("company_id", "=", env.company.id),
            ], limit=1)
            if not product:
                product = env["product.template"].create({
                    "name": "Servicio QA",
                    "type": "service",
                    "list_price": 100,
                    "sale_ok": True,
                    "company_id": env.company.id,
                })
            partner_id = partner.id
            lines = [{"product_id": product.product_variant_id.id, "quantity": 2, "price": 100}]
        if not partner_id:
            raise ValidationError("Selecciona un cliente.")
        if not isinstance(lines, list) or not lines:
            raise ValidationError("Agrega al menos un producto.")
        if any(not isinstance(line, dict) or set(line) - {"product_id", "quantity", "price"} for line in lines):
            raise ValidationError("Una línea contiene campos no permitidos.")
        result = env["sale.order"].ejrf_create_document({
            "partner_id": partner_id,
            "quick_sale": False,
            "lines": lines,
        })
        return result
    if tool_name == "sale_confirm":
        order_id = int(arguments.get("order_id") or 0)
        if not order_id:
            order = env["sale.order"].search([
                ("company_id", "=", env.company.id),
                ("state", "in", ["draft", "sent"]),
            ], limit=1)
            if not order:
                raise ValidationError("No hay una venta pendiente.")
            order_id = order.id
        return env["sale.order"].ejrf_confirm(order_id)
    if tool_name == "invoice_create":
        order_id = int(arguments.get("order_id") or 0)
        if not order_id:
            order = env["sale.order"].search([
                ("company_id", "=", env.company.id),
                ("state", "=", "sale"),
            ], limit=1)
            if not order:
                raise ValidationError("No hay una venta confirmada.")
            order_id = order.id
        return env["sale.order"].ejrf_invoice_sale(order_id)
    if tool_name == "payment_register":
        move_id = int(arguments.get("move_id") or 0)
        if not move_id:
            move = env["account.move"].search([
                ("company_id", "=", env.company.id),
                ("move_type", "=", "out_invoice"),
                ("state", "=", "posted"),
                ("payment_state", "not in", ["paid", "reversed"]),
            ], limit=1)
            if not move:
                raise ValidationError("No hay una factura pendiente.")
            move_id = move.id
        journal_id = int(arguments.get("journal_id") or 0)
        if not journal_id:
            journal = env["account.journal"].search([
                ("company_id", "=", env.company.id),
                ("type", "in", ["cash", "bank"]),
                ("active", "=", True),
            ], limit=1)
            if not journal:
                raise ValidationError("No hay un método de cobro disponible.")
            journal_id = journal.id
        return env["account.move"].ejrf_register_payment(
            move_id,
            float(arguments.get("amount") or 0),
            journal_id,
        )
    if tool_name == "receivables_query":
        filter_key = arguments.get("filter", "pending")
        if filter_key not in ("all", "pending", "partial", "overdue"):
            filter_key = "pending"
        return env["account.move"].ejrf_receivables(filter_key, int(arguments.get("limit", 50)))
    if tool_name == "sales_summary":
        return env["sale.order"].ejrf_dashboard()
    if tool_name == "website_publish":
        product_id = int(arguments.get("product_id") or 0)
        product = env["product.template"].browse(product_id)
        if not product_id:
            product = env["product.template"].search([
                ("company_id", "in", [False, env.company.id]),
                ("active", "=", True),
                ("name", "ilike", arguments.get("query", "")),
            ], limit=1)
        if not product.exists():
            raise ValidationError("Selecciona un producto válido.")
        product.check_access("write")
        if product.company_id and product.company_id != env.company:
            raise ValidationError("El producto pertenece a otra compañía.")
        product.write({"is_published": bool(arguments.get("published", True))})
        return {"id": product.id, "name": product.name, "is_published": product.is_published}
    if tool_name == "ecf_status":
        move_id = int(arguments.get("move_id") or 0)
        if not move_id:
            move = env["account.move"].search([
                ("company_id", "=", env.company.id),
                ("ejrf_ecf_type", "!=", False),
            ], limit=1, order="id desc")
            if not move:
                return []
            move_id = move.id
        move = env["account.move"].browse(move_id)
        move.check_access("read")
        if move.company_id != env.company:
            raise ValidationError("El documento pertenece a otra compañía.")
        return move.ejrf_get_ecf_data()
    raise ValidationError("Herramienta no implementada.")
