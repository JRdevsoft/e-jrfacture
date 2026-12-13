import math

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
    for name, value in arguments.items():
        kind = TOOLS[tool_name]["arguments"][name]
        valid = {
            "string": isinstance(value, str),
            "integer": type(value) is int,
            "number": type(value) in (int, float) and math.isfinite(value),
            "boolean": type(value) is bool,
            "array": isinstance(value, list),
        }[kind]
        if not valid:
            raise ValidationError("Revisa los datos de la operación.")


def check_permission(env, tool_name, arguments):
    validate_arguments(tool_name, arguments)
    if not env.user.has_group("base.group_user"):
        raise AccessError("El asistente solo está disponible para el personal del negocio.")
    model, operation = TOOLS[tool_name]["permission"].split(":")
    env[model].check_access(operation)
    if tool_name == "payment_register":
        env["account.payment.register"].check_access("create")


def prepare_confirmation(env, tool_name, arguments):
    """Resolve a specific target before the user approves any mutation."""
    check_permission(env, tool_name, arguments)
    references = {
        "sale_confirm": ("sale.order", "order_id"),
        "invoice_create": ("sale.order", "order_id"),
        "payment_register": ("account.move", "move_id"),
        "website_publish": ("product.template", "product_id"),
    }
    arguments = dict(arguments)
    details = []
    title = TOOLS[tool_name]["description"]
    if tool_name == "website_publish":
        title = "Publicar en web" if arguments.get("published", True) else "Retirar de la web"
    if tool_name in references:
        model, key = references[tool_name]
        if tool_name == "website_publish" and not arguments.get(key):
            query = (arguments.get("query") or "").strip()
            if not query:
                raise ValidationError("Indica el producto que deseas publicar.")
            matches = env[model].search([
                ("company_id", "in", [False, env.company.id]), ("name", "=ilike", query),
            ], limit=2)
            if len(matches) != 1:
                raise ValidationError("Selecciona un único producto por su nombre completo.")
            arguments[key] = matches.id
        if not arguments.get(key):
            raise ValidationError("Abre el documento que deseas utilizar o indica su número.")
        record = env[model].browse(arguments[key]).exists()
        if not record:
            raise ValidationError("El documento no está disponible.")
        record.check_access("read")
        if record.company_id and record.company_id != env.company:
            raise ValidationError("El documento pertenece a otra compañía.")
        details.append(record.display_name)
        if model in ("sale.order", "account.move"):
            details.append("Cliente: %s; total: %.2f %s" % (record.partner_id.name, record.amount_total, record.currency_id.name))
        if tool_name == "payment_register":
            if arguments.get("amount", 0) <= 0 or not arguments.get("journal_id"):
                raise ValidationError("Indica el monto y el número del método de cobro.")
            journal = env["account.journal"].browse(arguments["journal_id"]).exists()
            journal.check_access("read")
            if not journal or journal.company_id != env.company or journal.type not in ("cash", "bank"):
                raise ValidationError("Selecciona un método de cobro de la compañía activa.")
            details.append("Cobro: %.2f; método: %s" % (arguments["amount"], journal.name))
    elif tool_name in ("quotation_create", "sale_create"):
        if not arguments.get("partner_id") or not arguments.get("lines"):
            raise ValidationError("Indica el cliente y los artículos de la cotización.")
        partner = env["res.partner"].browse(arguments["partner_id"]).exists()
        partner.check_access("read")
        if not partner or (partner.company_id and partner.company_id != env.company):
            raise ValidationError("Selecciona un cliente de la compañía activa.")
        details.append("Cliente: %s; artículos: %s" % (partner.name, len(arguments["lines"])))
        for line in arguments["lines"]:
            if not isinstance(line, dict) or set(line) - {"product_id", "quantity", "price"}:
                raise ValidationError("Revisa los artículos de la cotización.")
            product = env["product.product"].browse(int(line.get("product_id") or 0)).exists()
            product.check_access("read")
            if not product or (product.company_id and product.company_id != env.company):
                raise ValidationError("Selecciona un artículo de la compañía activa.")
            quantity = float(line.get("quantity") or 0)
            price = float(line.get("price", product.lst_price))
            if not math.isfinite(quantity) or quantity <= 0 or not math.isfinite(price) or price < 0:
                raise ValidationError("Revisa cantidad y precio del artículo.")
            details.append("%g × %s; precio unitario %.2f" % (quantity, product.display_name, price))
    return arguments, {"title": title, "details": details}


def execute_tool(env, tool_name, arguments):
    check_permission(env, tool_name, arguments)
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
            raise ValidationError("Selecciona la venta que deseas confirmar.")
        return env["sale.order"].ejrf_confirm(order_id)
    if tool_name == "invoice_create":
        order_id = int(arguments.get("order_id") or 0)
        if not order_id:
            raise ValidationError("Selecciona la venta que deseas facturar.")
        return env["sale.order"].ejrf_invoice_sale(order_id)
    if tool_name == "payment_register":
        move_id = int(arguments.get("move_id") or 0)
        if not move_id:
            raise ValidationError("Selecciona la factura que deseas cobrar.")
        journal_id = int(arguments.get("journal_id") or 0)
        if not journal_id:
            raise ValidationError("Selecciona el método de cobro.")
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
