import hashlib
from datetime import date
from decimal import Decimal
from xml.etree import ElementTree as ET

from lxml import etree

from odoo import models


XSD_NS = "http://www.w3.org/2001/XMLSchema"


class EjrfOfficialECFBuilder(models.AbstractModel):
    _name = "ejrf_ecf.ecf_builder"
    _description = "Official e-CF XML builder"

    def build(self, move):
        ecf_type = move.ejrf_ecf_type or "31"
        xsd_name = "e-CF %s v.1.0.xsd" % ecf_type
        import os
        xsd_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "xsd", xsd_name)
        root_schema = etree.parse(xsd_path).getroot()
        ns = {"x": XSD_NS}

        ecf_element = root_schema.xpath('./x:element[@name="ECF"]', namespaces=ns)
        if not ecf_element:
            raise ValueError("El XSD oficial no define el elemento raíz ECF.")
        ecf_element = ecf_element[0]
        ecf_root = ET.Element("ECF")
        complex_node = self._resolve_complex(ecf_element, root_schema, ns)
        if complex_node is not None:
            sequence = complex_node.find("{%s}sequence" % XSD_NS)
            if sequence is not None:
                for child in sequence:
                    if child.tag == "{%s}element" % XSD_NS:
                        required = child.get("minOccurs", "1") not in ("0",)
                        if required:
                            self._fill_element(move, child, ecf_root, root_schema, ns)
                    elif child.tag == "{%s}choice" % XSD_NS:
                        for choice_child in child.findall("{%s}element" % XSD_NS):
                            if self._name_available(move, choice_child.get("name")):
                                self._fill_element(move, choice_child, ecf_root, root_schema, ns)
                                break
        ET.indent(ecf_root, space="  ")
        xml = ET.tostring(ecf_root, encoding="utf-8", xml_declaration=True)
        encf = "E%s%09d" % (ecf_type, move.id)
        return {
            "xml": xml.decode("utf-8"),
            "encf": encf,
            "hash": hashlib.sha256(xml).hexdigest(),
        }

    def _resolve_complex(self, element, root_schema, ns):
        complex_node = element.find("{%s}complexType" % XSD_NS)
        if complex_node is not None:
            return complex_node
        type_name = element.get("type")
        if type_name:
            local = type_name.split(":")[-1]
            for node in root_schema.xpath('./x:complexType[@name="' + local + '"]', namespaces=ns):
                return node
        return None

    def _fill_element(self, move, element, parent, root_schema, ns):
        name = element.get("name")
        if not name:
            return
        complex_node = self._resolve_complex(element, root_schema, ns)
        if complex_node is None:
            value = self._value_for(move, name)
            if value is not None:
                ET.SubElement(parent, name).text = value
            return

        container = ET.SubElement(parent, name)
        sequence = complex_node.find("{%s}sequence" % XSD_NS)
        if sequence is None:
            return
        for child in sequence:
            if child.tag == "{%s}element" % XSD_NS:
                required = child.get("minOccurs", "1") not in ("0",)
                if required:
                    self._fill_element(move, child, container, root_schema, ns)
            elif child.tag == "{%s}choice" % XSD_NS:
                for choice_child in child.findall("{%s}element" % XSD_NS):
                    if self._name_available(move, choice_child.get("name")):
                        self._fill_element(move, choice_child, container, root_schema, ns)
                        break

    def _name_available(self, move, name):
        value = self._value_for(move, name)
        return value is not None

    def _value_for(self, move, name):
        company = move.company_id
        partner = move.partner_id
        total = Decimal(str(move.amount_total or 0)).quantize(Decimal("0.01"))
        untaxed = Decimal(str(move.amount_untaxed or 0)).quantize(Decimal("0.01"))
        tax = Decimal(str(move.amount_tax or 0)).quantize(Decimal("0.01"))
        today = date.today().isoformat()
        values = {
            "Version": "1.0",
            "TipoeCF": move.ejrf_ecf_type or "31",
            "eNCF": ("E%s%09d" % (move.ejrf_ecf_type or "31", move.id)),
            "FechaVencimientoSecuencia": "2099-12-31",
            "IndicadorMontoGravado": "1",
            "TipoIngresos": "01",
            "TipoPago": "1",
            "FormaPago": "1",
            "MontoPago": format(total, ".2f"),
            "RNCEmisor": (company.ejrf_ecf_rnc or company.vat or "").replace("-", "").strip() or "131000000",
            "RazonSocialEmisor": company.name[:150],
            "NombreComercial": (company.ejrf_trade_name or "")[:150] if company.ejrf_trade_name else None,
            "DireccionEmisor": (company.street or "Dirección QA")[:100],
            "TelefonoEmisor": (company.phone or "8095550101")[:20],
            "CorreoEmisor": (company.email or "")[:100] if company.email else None,
            "FechaEmision": today,
            "RNCComprador": (partner.vat or "").replace("-", "").strip() if partner and partner.vat else "000000000",
            "IdentificadorExtranjero": "N/A" if partner and partner.country_id and partner.country_id.code != "DO" else None,
            "RazonSocialComprador": (partner.name or "Consumidor final")[:150],
            "DireccionComprador": (partner.street or "")[:100] if partner and partner.street else None,
            "CorreoComprador": (partner.email or "")[:100] if partner and partner.email else None,
            "MontoGravadoTotal": format(untaxed, ".2f"),
            "MontoGravadoI1": "0.00",
            "MontoGravadoI2": "0.00",
            "MontoGravadoI3": "0.00",
            "MontoExento": "0.00",
            "ITBIS1": "18",
            "ITBIS2": "16",
            "ITBIS3": "0",
            "TotalITBIS": format(tax, ".2f"),
            "TotalITBIS1": format(tax, ".2f"),
            "TotalITBIS2": "0.00",
            "TotalITBIS3": "0.00",
            "MontoTotal": format(total, ".2f"),
            "MontoTotalCh": format(total, ".2f"),
            "CodigoSeguridadeCF": "QAONLY",
            "NumeroPagina": "1",
        }
        if name.startswith("Cantidad") and name != "CantidadBulto":
            return "1.00"
        if name.startswith("Monto") or name.startswith("Total") or name.startswith("Precio"):
            if name not in values:
                return "0.00"
        if name in ("Nomenclatura", "IndicadorFacturacion", "IndicadorBienoServicio"):
            return "1"
        if name in ("DescripcionItem", "Descripcion"):
            return "Artículo QA"
        if name in ("UnidadMedida", "UnidadMedidaItem"):
            return "43"
        if name in ("CantidadItem", "Cantidad"):
            return "1.00"
        if name in ("PrecioUnitario", "PrecioUnitarioItem"):
            return format(untaxed, ".2f")
        if name in ("MontoItem", "MontoItemLínea", "MontoItemLinea"):
            return format(untaxed, ".2f")
        if name in ("NumeroLinea", "NumeroLineaDetalle"):
            return "1"
        if name in ("NcfReferencia", "NCFModificado"):
            return None
        return values.get(name)
