import os

from lxml import etree
from odoo import Command
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestEjrfECF(TransactionCase):
    def setUp(self):
        super().setUp()
        self.company = self.env.company
        admin = self.env.ref("base.user_admin")
        admin.group_ids = [
            Command.link(self.env.ref("ejrf_ecf.group_ecf_billing").id),
            Command.link(self.env.ref("ejrf_ecf.group_ecf_admin").id),
        ]
        self.company.write({
            "ejrf_ecf_rnc": "131000000",
            "ejrf_ecf_environment": "mock",
            "ejrf_ecf_enabled": True,
            "ejrf_ecf_signer": "mock",
        })
        self.partner = self.env["res.partner"].create({
            "name": "Cliente QA fiscal",
            "vat": "131000001",
            "company_id": self.company.id,
        })
        self.product = self.env["product.product"].create({
            "name": "Producto fiscal QA",
            "list_price": 100,
            "type": "consu",
            "company_id": self.company.id,
        })

    def _invoice(self, ecf_type="31"):
        move = self.env["account.move"].create({
            "move_type": "out_invoice",
            "partner_id": self.partner.id,
            "company_id": self.company.id,
            "ejrf_ecf_type": ecf_type,
            "invoice_line_ids": [Command.create({
                "product_id": self.product.id,
                "quantity": 2,
                "price_unit": 100,
                "name": "Producto fiscal QA",
            })],
        })
        move.action_post()
        return move

    def test_technical_xml_and_status_cannot_be_forged_by_billing_user(self):
        move = self._invoice()
        user = self.env["res.users"].with_context(no_reset_password=True).create({
            "name": "Cobros sin fiscal QA", "login": "ejrf-fiscal-restricted-qa",
            "company_id": self.company.id, "company_ids": [Command.set([self.company.id])],
            "group_ids": [Command.set([self.env.ref("ejrf_commerce.group_ejrf_billing").id])],
        })
        with self.assertRaises(AccessError):
            move.with_user(user).read(["ejrf_ecf_xml"])
        with self.assertRaises(AccessError):
            move.with_user(user).write({"ejrf_ecf_state": "accepted"})
        with self.assertRaises(AccessError):
            move.with_user(user).with_context(_ejrf_fiscal_result=True).write({"ejrf_ecf_state": "accepted"})
        with self.assertRaises(AccessError):
            self.env["account.move"].with_user(user).create({"move_type": "out_invoice", "partner_id": self.partner.id, "ejrf_ecf_state": "accepted"})

    def test_fiscal_action_rejects_other_active_company(self):
        move = self._invoice()
        other = self.env["res.company"].create({"name": "Otra compañía fiscal M08 QA"})
        with self.assertRaises(ValidationError):
            self.env["account.move"].with_company(other).ejrf_prepare_electronic(move.id)

    XSD_NS = "http://www.w3.org/2001/XMLSchema"

    def _fill_simple_fixture(self, element, simple_types):
        name = element.get("name") or ""
        type_name = (element.get("type") or "").split(":")[-1]
        simple = simple_types.get(type_name)
        if simple is not None:
            enumeration = simple.find("{%s}restriction/{%s}enumeration" % (self.XSD_NS, self.XSD_NS))
            if enumeration is not None:
                return enumeration.get("value")
            restriction = simple.find("{%s}restriction" % self.XSD_NS)
            if restriction is not None:
                length = restriction.find("{%s}length" % self.XSD_NS)
                minimum = restriction.find("{%s}minLength" % self.XSD_NS)
                size = int(length.get("value")) if length is not None else (
                    int(minimum.get("value")) if minimum is not None else 1
                )
                if "RNC" in name:
                    return "131000000"
                if "eNCF" in name:
                    return "E" + ("1" * max(size - 1, 12))
                if "FechaHora" in name:
                    return "01-01-2020 12:00:00"
                if "Fecha" in name:
                    return "01-01-2020"
                if size > 1:
                    return "1" * size
        if "RNC" in name:
            return "131000000"
        if "eNCF" in name:
            return "E" + ("1" * 12)
        if "FechaHora" in name:
            return "01-01-2020 12:00:00"
        if "Fecha" in name:
            return "01-01-2020"
        if "Monto" in name or "Total" in name or "Precio" in name:
            return "1.00"
        if "Cantidad" in name:
            return "1.00"
        return "1"

    def _fill_fixture_complex(self, root_schema, complex_type, parent, simple_types):
        sequence = complex_type.find("{%s}sequence" % self.XSD_NS)
        if sequence is None:
            return
        for child in sequence:
            if child.tag == "{%s}element" % self.XSD_NS:
                if child.get("minOccurs", "1") != "0":
                    self._fill_fixture_element(root_schema, child, parent, simple_types)
            elif child.tag == "{%s}choice" % self.XSD_NS:
                options = child.findall("{%s}element" % self.XSD_NS)
                if options:
                    self._fill_fixture_element(root_schema, options[0], parent, simple_types)
            elif child.tag == "{%s}any" % self.XSD_NS:
                if child.get("minOccurs", "1") != "0":
                    etree.SubElement(parent, "DGIIQA")

    def _fill_fixture_element(self, root_schema, element, parent, simple_types):
        name = element.get("name")
        if not name:
            return
        inline = element.find("{%s}complexType" % self.XSD_NS)
        type_name = (element.get("type") or "").split(":")[-1]
        named = root_schema.find("{%s}complexType[@name='%s']" % (self.XSD_NS, type_name))
        complex_type = inline if inline is not None else named
        if complex_type is None:
            etree.SubElement(parent, name).text = self._fill_simple_fixture(element, simple_types)
            return
        container = etree.SubElement(parent, name)
        self._fill_fixture_complex(root_schema, complex_type, container, simple_types)

    def _minimal_ecf_fixture(self, xsd_path):
        parser = etree.XMLParser(resolve_entities=False)
        root_schema = etree.parse(xsd_path, parser).getroot()
        simple_types = {
            node.get("name"): node
            for node in root_schema.findall("{%s}simpleType" % self.XSD_NS)
            if node.get("name")
        }
        ecf = root_schema.find("{%s}element[@name='ECF']" % self.XSD_NS)
        document = etree.Element("ECF")
        if ecf is not None:
            self._fill_fixture_complex(
                root_schema, ecf.find("{%s}complexType" % self.XSD_NS), document, simple_types
            )
        return etree.tostring(document, xml_declaration=True, encoding="utf-8")

    def test_mock_types_31_through_47_generate_and_validate(self):
        for ecf_type in ("31", "32", "33", "34", "41", "43", "44", "45", "46", "47"):
            xsd_name = "e-CF %s v.1.0.xsd" % ecf_type
            xsd_path = os.path.join(
                os.path.dirname(os.path.dirname(__file__)),
                "data",
                "xsd",
                xsd_name,
            )
            self.assertTrue(os.path.isfile(xsd_path), xsd_name)
            move = self._invoice(ecf_type)
            built = self.env["ejrf_ecf.ecf_builder"].build(move)
            self.assertIn("<ECF>", built["xml"])
            if ecf_type == "31":
                validation = self.env["ejrf_ecf.ecf_validator"].validate(
                    built["xml"], ecf_type, environment="mock"
                )
                self.assertEqual(validation["mode"], "official-xsd-unavailable-mock")
                self.assertEqual(validation["xsd_status"], "OFFICIAL_SCHEMA_INVALID")
            else:
                with self.assertRaises(ValidationError):
                    self.env["ejrf_ecf.ecf_validator"].validate(
                        built["xml"], ecf_type, environment="mock"
                    )

    def test_invalid_xml_fixture_fails_for_compilable_ecf_schemas(self):
        for ecf_type in ("32", "33", "34", "41", "43", "44", "45", "46", "47"):
            move = self._invoice(ecf_type)
            xsd_name = "e-CF %s v.1.0.xsd" % ecf_type
            xsd_path = os.path.join(
                os.path.dirname(os.path.dirname(__file__)),
                "data",
                "xsd",
                xsd_name,
            )
            schema = etree.XMLSchema(etree.parse(xsd_path))
            fixture = self._minimal_ecf_fixture(xsd_path)
            self.assertTrue(schema.validate(etree.fromstring(fixture)),
                            "Valid fixture failed for %s: %s" % (
                                ecf_type,
                                "; ".join(error.message for error in schema.error_log),
                            ))
            invalid_document = etree.fromstring(b"<ECF/>")
            self.assertFalse(schema.validate(invalid_document), xsd_name)

    def test_official_xsd_compile_failures_are_expected_not_skipped(self):
        cases = {
            "e-CF 31 v.1.0.xsd": "IndicadorServicioTodoIncluidoType",
            "ACECF v.1.0.xsd": "not a valid regular expression",
            "RFCE 32 v.1.0.xsd": "not a valid regular expression",
        }
        xsd_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "xsd")
        for filename, expected_fragment in cases.items():
            with self.subTest(filename=filename):
                xsd_path = os.path.join(xsd_dir, filename)
                with self.assertRaises(etree.XMLSchemaParseError) as raised:
                    etree.XMLSchema(etree.parse(xsd_path))
                self.assertIn(expected_fragment, str(raised.exception))

    def test_signature_verifies_and_rejects_alteration(self):
        move = self._invoice("31")
        built = self.env["ejrf_ecf.ecf_builder"].build(move)
        signer = self.env["ejrf_ecf.qa_signer"]
        signed = signer.sign(built["xml"])
        self.assertTrue(signer.verify(signed["xml"]))
        altered = signed["xml"].replace("Cliente QA fiscal", "Documento alterado", 1)
        self.assertFalse(signer.verify(altered))

    def test_mock_dgii_send_status_accept_and_reject(self):
        accepted = self._invoice("31")
        prepared = accepted.with_user(self.env.ref("base.user_admin")).ejrf_prepare_electronic(accepted.id)
        self.assertEqual(prepared["state"], "ready")
        self.assertTrue(self.env["ejrf_ecf.qa_signer"].verify(accepted.ejrf_ecf_signed_xml))
        sent = accepted.with_user(self.env.ref("base.user_admin")).ejrf_send_mock(accepted.id)
        self.assertEqual(sent["state"], "processing")
        self.assertTrue(accepted.ejrf_ecf_track_id.startswith("MOCK-"))
        status = accepted.with_user(self.env.ref("base.user_admin")).ejrf_query_mock(accepted.id)
        self.assertEqual(status["state"], "accepted")
        html, _ = self.env["ir.actions.report"]._render_qweb_html("ejrf_ecf.action_report_ejrf_ecf", accepted.ids)
        self.assertIn(b"MOCK", html)
        self.assertIn(accepted.ejrf_encf.encode(), html)

        rejected = self._invoice("31")
        rejected.ejrf_ecf_mock_scenario = "reject"
        rejected.with_user(self.env.ref("base.user_admin")).ejrf_prepare_electronic(rejected.id)
        rejected.with_user(self.env.ref("base.user_admin")).ejrf_send_mock(rejected.id)
        status = rejected.with_user(self.env.ref("base.user_admin")).ejrf_query_mock(rejected.id)
        self.assertIn(status["state"], ("rejected", "mock_rejected"))

    def test_real_environment_is_blocked_without_official_configuration(self):
        move = self._invoice("31")
        self.company.ejrf_ecf_environment = "prod"
        move.ejrf_ecf_environment = "prod"
        with self.assertRaises(ValidationError):
            move.with_user(self.env.ref("base.user_admin")).ejrf_prepare_electronic(move.id)

    def test_regular_user_cannot_prepare_ecf(self):
        regular = self.env["res.users"].with_context(no_reset_password=True).create({
            "name": "Sin permisos fiscales",
            "login": "ejrf-no-fiscal-permission",
            "company_id": self.company.id,
            "company_ids": [Command.set([self.company.id])],
        })
        move = self._invoice("31")
        with self.assertRaises(Exception):
            move.with_user(regular).ejrf_prepare_electronic(move.id)
