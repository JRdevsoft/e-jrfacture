import csv
from io import StringIO

from odoo import _, http
from odoo.exceptions import AccessError
from odoo.http import request
from odoo.http.stream import content_disposition


EXPORTS = {
    "customers": ("res.partner", ["name", "phone", "email"], ["Name", "Phone", "Email"]),
    "products": ("product.template", ["name", "default_code", "list_price"], ["Name", "Code", "Price"]),
    "orders": ("sale.order", ["name", "partner_id", "date_order", "state", "amount_total"], ["Number", "Customer", "Date", "State", "Total"]),
    "invoices": ("account.move", ["name", "partner_id", "invoice_date", "state", "amount_total", "amount_residual"], ["Number", "Customer", "Date", "State", "Total", "Outstanding"]),
}


class CommercialExport(http.Controller):
    @http.route("/ejrf/export/<kind>", type="http", auth="user", methods=["GET"], readonly=True)
    def export(self, kind, **kwargs):
        if kind not in EXPORTS or not request.env.user._is_internal() or not request.env.user.has_group("base.group_allow_export"):
            return request.make_response(_("You do not have permission to export this information."), status=403)
        model, columns, labels = EXPORTS[kind]
        records = request.env[model]
        try:
            records.check_access("read")
            domain = [("company_id", "in", [False, request.env.company.id])] if kind in ("customers", "products") else [("company_id", "=", request.env.company.id)]
            if kind == "invoices":
                domain.append(("move_type", "in", ["out_invoice", "out_refund"]))
            output = StringIO()
            writer = csv.writer(output)
            translated_labels = {"Name": _("Name"), "Phone": _("Phone"), "Email": _("Email"),
                "Code": _("Code"), "Price": _("Price"), "Number": _("Number"), "Customer": _("Customer"),
                "Date": _("Date"), "State": _("State"), "Total": _("Total"), "Outstanding": _("Outstanding")}
            writer.writerow([translated_labels[label] for label in labels])
            last_id = 0
            while True:
                batch = records.search(domain + [("id", ">", last_id)], order="id", limit=500)
                if not batch:
                    break
                data = batch.export_data(columns)["datas"]
                for row in data:
                    writer.writerow(["'" + value if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r")) else value for value in row])
                last_id = batch[-1].id
        except AccessError:
            return request.make_response(_("You do not have permission to export this information."), status=403)
        return request.make_response("\ufeff" + output.getvalue(), headers=[("Content-Type", "text/csv; charset=utf-8"),
            ("Content-Disposition", content_disposition(kind + ".csv")), ("Cache-Control", "no-store")])
