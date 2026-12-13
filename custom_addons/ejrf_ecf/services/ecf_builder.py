import hashlib
from decimal import Decimal
from xml.etree import ElementTree as ET

from odoo import models


class EjrfMockECFBuilder(models.AbstractModel):
    _name = "ejrf_ecf.ecf_builder"
    _description = "e-CF QA mock XML builder"

    def build(self, move):
        root = ET.Element("EjrfMockECF", {"environment": "MOCK", "purpose": "QA_ONLY_NOT_DGII"})
        ET.SubElement(root, "Type").text = move.ejrf_ecf_type or ""
        encf = "E%sMOCK%09d" % (move.ejrf_ecf_type, move.id)
        ET.SubElement(root, "ENCF").text = encf
        ET.SubElement(root, "IssuerRNC").text = move.company_id.ejrf_ecf_rnc or move.company_id.vat or ""
        ET.SubElement(root, "IssuerName").text = move.company_id.name
        if move.partner_id:
            ET.SubElement(root, "ReceiverName").text = move.partner_id.name or ""
            ET.SubElement(root, "ReceiverRNC").text = move.partner_id.vat or ""

        lines = ET.SubElement(root, "Lines")
        for line in move.invoice_line_ids:
            item = ET.SubElement(lines, "Line")
            ET.SubElement(item, "Description").text = line.name or line.product_id.name or ""
            ET.SubElement(item, "Quantity").text = str(Decimal(str(line.quantity)).quantize(Decimal("0.01")))
            ET.SubElement(item, "UnitPrice").text = str(Decimal(str(line.price_unit)).quantize(Decimal("0.0001")))
            tax_amount = Decimal(str(line.price_total)) - Decimal(str(line.price_subtotal))
            ET.SubElement(item, "Tax").text = str(tax_amount.quantize(Decimal("0.01")))
            ET.SubElement(item, "Subtotal").text = str(Decimal(str(line.price_subtotal)).quantize(Decimal("0.01")))

        totals = ET.SubElement(root, "Totals")
        ET.SubElement(totals, "Currency").text = move.currency_id.name
        ET.SubElement(totals, "Untaxed").text = str(Decimal(str(move.amount_untaxed)).quantize(Decimal("0.01")))
        ET.SubElement(totals, "Tax").text = str(Decimal(str(move.amount_tax)).quantize(Decimal("0.01")))
        ET.SubElement(totals, "Total").text = str(Decimal(str(move.amount_total)).quantize(Decimal("0.01")))
        ET.indent(root, space="  ")
        xml = ET.tostring(root, encoding="utf-8", xml_declaration=True)
        return {
            "xml": xml.decode("utf-8"),
            "encf": encf,
            "hash": hashlib.sha256(xml).hexdigest(),
        }
