import os

from odoo import Command
from odoo.exceptions import ValidationError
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
            with self.assertRaises(ValidationError):
                self.env["ejrf_ecf.ecf_validator"].validate(built["xml"], ecf_type)

    def test_signature_verifies_and_rejects_alteration(self):
        move = self._invoice("31")
        built = self.env["ejrf_ecf.ecf_builder"].build(move)
        signer = self.env["ejrf_ecf.qa_signer"]
        signed = signer.sign(built["xml"])
        self.assertTrue(signer.verify(signed["xml"]))
        altered = signed["xml"].replace("Cliente QA fiscal", "Documento alterado", 1)
        self.assertFalse(signer.verify(altered))

    def test_mock_dgii_send_status_accept_and_reject(self):
        accepted = self._invoice("32")
        built = self.env["ejrf_ecf.ecf_builder"].build(accepted)
        signed = self.env["ejrf_ecf.qa_signer"].sign(built["xml"])
        accepted.write({
            "ejrf_ecf_environment": "mock",
            "ejrf_ecf_xml": built["xml"],
            "ejrf_ecf_signed_xml": signed["xml"],
            "ejrf_ecf_state": "ready",
            "ejrf_encf": built["encf"],
            "ejrf_ecf_hash": built["hash"],
        })
        sent = accepted.with_user(self.env.ref("base.user_admin")).ejrf_send_mock(accepted.id)
        self.assertEqual(sent["state"], "processing")
        self.assertTrue(accepted.ejrf_ecf_track_id.startswith("MOCK-"))
        status = accepted.with_user(self.env.ref("base.user_admin")).ejrf_query_mock(accepted.id)
        self.assertEqual(status["state"], "accepted")

        rejected = self._invoice("31")
        rejected.ejrf_ecf_mock_scenario = "reject"
        built = self.env["ejrf_ecf.ecf_builder"].build(rejected)
        signed = self.env["ejrf_ecf.qa_signer"].sign(built["xml"])
        rejected.write({
            "ejrf_ecf_environment": "mock",
            "ejrf_ecf_xml": built["xml"],
            "ejrf_ecf_signed_xml": signed["xml"],
            "ejrf_ecf_state": "ready",
            "ejrf_encf": built["encf"],
            "ejrf_ecf_hash": built["hash"],
        })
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
