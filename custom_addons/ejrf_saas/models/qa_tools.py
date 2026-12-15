"""Fixed, authenticated QA tools. No arbitrary model/method dispatch or database access."""
import hashlib
import json
import re

from odoo import Command, _, api, models
from odoo.exceptions import AccessError, ValidationError


class SaasQaTools(models.Model):
    _inherit = "ejrf.saas.access"

    @api.model
    def _qa_scope(self):
        self._operator()
        if self.env.cr.dbname != "ejrf_dev" and not re.fullmatch(r"ejrf_qa_[a-z0-9_]+", self.env.cr.dbname):
            raise AccessError(_("This tool is available only in development and QA databases."))

    @api.model
    def ejrf_qa_seed_fixture(self, portal_password):
        self._qa_scope()
        self._check_operation()
        config = self.env["ir.config_parameter"].sudo()
        if config.get_str("ejrf_saas.qa_fixture"):
            return self.ejrf_qa_snapshot()
        if not isinstance(portal_password, str) or len(portal_password) < 20 or not all((
            any(c.isupper() for c in portal_password), any(c.islower() for c in portal_password),
            any(c.isdigit() for c in portal_password), any(not c.isalnum() for c in portal_password),
        )):
            raise ValidationError(_("Use a strong QA password of at least 20 characters."))
        company = self.env.company
        # A fresh QA database needs a native, neutral chart to test accounting.
        # Never replace an existing chart or modify the development company's accounting.
        if not company.chart_template:
            if not self.env.cr.dbname.startswith("ejrf_qa_") or self.env["account.move"].search_count([]):
                raise ValidationError(_("Configure accounting before preparing these QA documents."))
            self.env["account.chart.template"].try_loading("generic_coa", company, install_demo=False)
        label = "A" if self.env.cr.dbname == "ejrf_dev" else "B"
        marker = "QA M09 " + label
        portal = self.env["res.users"].with_context(no_reset_password=True).create({
            "name": marker + " Portal", "login": "m09.portal." + label.lower() + "@example.test",
            "password": portal_password, "lang": "es_ES", "company_id": company.id,
            "company_ids": [Command.set(company.ids)], "group_ids": [Command.set(self.env.ref("base.group_portal").ids)],
        })
        portal.partner_id.write({"company_id": company.id, "name": marker + " Customer"})
        product = self.env["product.template"].ejrf_create_article({"name": marker + " Service", "type": "service", "price": 123})
        self.env["product.template"].ejrf_set_article_publication(product["id"], True, "both")
        payload = {"partner_id": portal.partner_id.id, "lines": [{"product_id": product["product_id"], "quantity": 1, "price": 123}]}
        quote = self.env["sale.order"].ejrf_create_document(payload)
        order = self.env["sale.order"].ejrf_create_document(payload)
        self.env["sale.order"].ejrf_confirm(order["id"])
        invoice = self.env["sale.order"].ejrf_invoice_sale(order["id"])
        methods = self.env["account.move"].ejrf_payment_methods()
        if not methods:
            raise ValidationError(_("Configure a QA cash or bank journal before testing payments."))
        self.env["account.move"].ejrf_register_payment(invoice["id"], 10, methods[0]["id"])
        attachment = self.env["ir.attachment"].create({"name": marker + ".txt", "raw": (marker + " private attachment").encode(),
            "res_model": "sale.order", "res_id": order["id"], "mimetype": "text/plain"})
        config.set_str("ejrf_saas.qa_fixture", json.dumps({"marker": marker, "portal_id": portal.id,
            "customer_id": portal.partner_id.id, "product_id": product["id"], "variant_id": product["product_id"],
            "quote_id": quote["id"], "order_id": order["id"], "invoice_id": invoice["id"], "attachment_id": attachment.id,
            "journal_id": methods[0]["id"]}))
        return self.ejrf_qa_snapshot()

    @api.model
    def ejrf_qa_snapshot(self):
        self._qa_scope()
        raw = self.env["ir.config_parameter"].sudo().get_str("ejrf_saas.qa_fixture")
        if not raw:
            return {"prepared": False}
        fixture = json.loads(raw)
        order = self.env["sale.order"].browse(fixture["order_id"])
        invoice = self.env["account.move"].browse(fixture["invoice_id"])
        attachment = self.env["ir.attachment"].browse(fixture["attachment_id"])
        fixture.update(prepared=True, portal_login=self.env["res.users"].browse(fixture["portal_id"]).login,
            customer=self.env["res.partner"].browse(fixture["customer_id"]).name,
            product=self.env["product.template"].browse(fixture["product_id"]).name,
            quote=self.env["sale.order"].browse(fixture["quote_id"]).name,
            order=order.name, order_state=order.state, order_total=order.amount_total,
            invoice=invoice.name, invoice_state=invoice.state, invoice_total=invoice.amount_total,
            residual=invoice.amount_residual, payment_state=invoice.payment_state,
            store_fname=attachment.store_fname, sha256=hashlib.sha256(attachment.raw).hexdigest(),
            counts={model: self.env[model].search_count([]) for model in (
                "res.users", "res.partner", "product.template", "sale.order", "account.move", "account.payment")},
            events=self.env["ejrf.saas.event"].search_count([]),
            access=self.ejrf_get_access_status())
        return fixture
