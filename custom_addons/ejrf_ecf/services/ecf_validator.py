import os
from xml.etree import ElementTree as ET

from lxml import etree

from odoo import _, models
from odoo.exceptions import ValidationError


class EjrfECFValidator(models.AbstractModel):
    _name = "ejrf_ecf.ecf_validator"
    _description = "e-CF XML validator"

    def validate(self, xml_text, ecf_type, environment="mock"):
        xml_bytes = xml_text.encode("utf-8")
        try:
            ET.fromstring(xml_bytes)
        except ET.ParseError as error:
            raise ValidationError(_("El XML generado no es válido.") ) from error

        xsd_name = "e-CF %s v.1.0.xsd" % ecf_type
        xsd_path = os.path.join(
            os.path.dirname(os.path.dirname(__file__)),
            "data",
            "xsd",
            xsd_name,
        )
        if os.path.isfile(xsd_path):
            try:
                schema_doc = etree.parse(xsd_path)
                schema = etree.XMLSchema(schema_doc)
            except etree.XMLSchemaError as error:
                detail = str(error)
                if environment == "mock":
                    return {
                        "valid": True,
                        "mode": "official-xsd-unavailable-mock",
                        "type": ecf_type,
                        "official_xsd_compile_error": detail,
                        "xsd_status": "OFFICIAL_SCHEMA_INVALID",
                    }
                raise ValidationError(
                    _("Validación XSD bloqueada: el esquema oficial no compila. Detalle técnico: %s") % detail
                ) from error

            document = etree.fromstring(xml_bytes)
            if not schema.validate(document):
                detail = "; ".join(error.message for error in schema.error_log)
                raise ValidationError(
                    _("Esta factura necesita una corrección antes de enviarse a DGII. Detalle técnico: %s") % detail
                )
            return {"valid": True, "mode": "official-xsd", "type": ecf_type}

        raise ValidationError(
            _("No hay un XSD oficial vigente configurado para este comprobante.")
        )
