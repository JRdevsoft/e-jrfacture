import re


class AIProvider:
    def get_status(self):
        raise NotImplementedError

    def interpret(self, message, context):
        raise NotImplementedError


class MockAIProvider(AIProvider):
    def get_status(self):
        return "MOCK"

    def interpret(self, message, context):
        text = (message or "").strip().lower()
        if not text:
            return {"reply": "Escribe qué necesitas.", "tool": None}
        if "ventas de hoy" in text or "vendí hoy" in text or "vendi hoy" in text:
            return {"reply": "Voy a consultar las ventas de hoy.", "tool": "sales_summary", "arguments": {"period": "today"}}
        if "factur" in text and ("pendiente" in text or "buscar" in text):
            return {"reply": "Voy a buscar facturas pendientes.", "tool": "receivables_query", "arguments": {"filter": "pending", "limit": 20}}
        if "cuánto me deben" in text or "cuanto me deben" in text or "cuentas por cobrar" in text:
            return {"reply": "Voy a consultar las cuentas por cobrar.", "tool": "receivables_query", "arguments": {"filter": "pending", "limit": 50}}
        if "crear cliente" in text or "registrar cliente" in text:
            match = re.search(r"(?:llamad[oa]|cliente)\s+(.+)$", text)
            name = match.group(1).strip().title() if match else ""
            name = name.replace(" qa", " QA").strip() or "Cliente QA"
            return {"reply": "Voy a registrar el cliente.", "tool": "customer_create", "arguments": {"name": name}}
        if ("buscar" in text or "busca" in text) and "cliente" in text:
            match = re.search(r"cliente(?: llamado| llamado)?\s*(.*)", text)
            query = match.group(1).strip() if match else ""
            query = query if query not in ("busca", "buscar") else ""
            return {"reply": "Voy a buscar el cliente.", "tool": "customer_search", "arguments": {"query": query}}
        if "buscar" in text and ("comercial" in text or "abc" in text):
            return {"reply": "Voy a buscar el cliente.", "tool": "customer_search", "arguments": {"query": text.replace("busca", "").replace("comercial", "Comercial").strip()}}
        if "producto" in text and ("buscar" in text or "muéstrame" in text or "muestrame" in text):
            query = text.replace("busca", "").replace("buscar", "").replace("producto", "").replace("muéstrame", "").replace("muestrame", "").strip()
            return {"reply": "Voy a buscar el producto.", "tool": "product_search", "arguments": {"query": query}}
        if "crear cotización" in text or "crear cotizacion" in text:
            match = re.search(r"cliente\s+(\d+)\s+art[ií]culo\s+(\d+)\s+cantidad\s+([\d.]+)\s+precio\s+([\d.]+)", text)
            arguments = {"partner_id": int(match[1]), "lines": [{"product_id": int(match[2]), "quantity": float(match[3]), "price": float(match[4])}]} if match else {}
            return {"reply": "Voy a preparar una cotización.", "tool": "quotation_create", "arguments": arguments}
        if "crear venta" in text or "crea una venta" in text:
            return {"reply": "Voy a preparar una venta.", "tool": "sale_create", "arguments": {}}
        if "confirma" in text or "confirmar" in text:
            order_id = context.get("record_id") if context.get("record_model") == "sale.order" else 0
            target = re.search(r"venta\s+(\d+)", text)
            order_id = int(target[1]) if target else order_id
            return {"reply": "Confirmar requiere autorización.", "tool": "sale_confirm", "arguments": {"order_id": order_id}}
        if "genera" in text and "factura" in text:
            order_id = context.get("record_id") if context.get("record_model") == "sale.order" else 0
            target = re.search(r"venta\s+(\d+)", text)
            order_id = int(target[1]) if target else order_id
            return {"reply": "Generar una factura requiere confirmación.", "tool": "invoice_create", "arguments": {"order_id": order_id}}
        if "estado" in text and ("e-cf" in text or "ecf" in text):
            return {"reply": "Voy a consultar el estado e-CF.", "tool": "ecf_status", "arguments": {"move_id": context.get("record_id") if context.get("record_model") == "account.move" else 0}}
        payment = re.search(r"(?:pago|cobro)\s+(?:de\s+)?([\d,.]+)", text)
        if payment:
            amount = float(payment.group(1).replace(",", ""))
            target = re.search(r"factura\s+(\d+)", text)
            method = re.search(r"m[eé]todo\s+(\d+)", text)
            return {
                "reply": "Voy a preparar el cobro.",
                "tool": "payment_register",
                "arguments": {
                    "move_id": int(target[1]) if target else (context.get("record_id") if context.get("record_model") == "account.move" else 0),
                    "amount": amount,
                    "journal_id": int(method[1]) if method else 0,
                },
            }
        if "publica" in text or "despublica" in text:
            published = "despublica" not in text
            query = re.sub(r"^(?:despublica|publica)\s+(?:producto\s+)?", "", text).strip()
            return {
                "reply": "Voy a preparar el cambio de publicación.",
                "tool": "website_publish",
                "arguments": {"product_id": 0, "published": published, "query": query},
            }
        if "pendiente" in text:
            return {"reply": "Voy a consultar facturas pendientes.", "tool": "receivables_query", "arguments": {"filter": "pending", "limit": 20}}
        return {"reply": "Entendido. Indica con más detalle qué deseas consultar o crear.", "tool": None}


class ExternalAIProvider(AIProvider):
    def get_status(self):
        return "NOT_CONFIGURED"

    def interpret(self, message, context):
        return {"reply": "El asistente externo no está configurado.", "tool": None, "status": "NOT_CONFIGURED"}
