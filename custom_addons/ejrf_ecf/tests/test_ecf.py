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
            move = self._invoice(ecf_type)
            result = self.env["sale.order"].sudo()
            data = move.with_user(self.env.ref("base.user_admin")).ejrf_prepare_electronic(move.id)
            self.assertEqual(data["type"], ecf_type)
            self.assertTrue(move.ejrf_ecf_xml)
            self.assertTrue(move.ejrf_ecf_signed_xml)
            self.assertTrue(move.ejrf_encf)
            self.assertEqual(move.ejrf_ecf_environment, "mock")

    def test_signature_verifies_and_rejects_alteration(self):
        move = self._invoice("31")
        move.with_user(self.env.ref("base.user_admin")).ejrf_prepare_electronic(move.id)
        signer = self.env["ejrf_ecf.qa_signer"]
        self.assertTrue(signer.verify(move.ejrf_ecf_signed_xml))
        altered = move.ejrf_ecf_signed_xml.replace("Producto fiscal QA", "Documento alterado", 1)
        self.assertFalse(signer.verify(altered))

    def test_mock_dgii_send_status_accept_and_reject(self):
        accepted = self._invoice("32")
        accepted.with_user(self.env.ref("base.user_admin")).ejrf_prepare_electronic(accepted.id)
        sent = accepted.with_user(self.env.ref("base.user_admin")).ejrf_send_mock(accepted.id)
        self.assertEqual(sent["state"], "processing")
        self.assertTrue(accepted.ejrf_ecf_track_id.startswith("MOCK-"))
        status = accepted.with_user(self.env.ref("base.user_admin")).ejrf_query_mock(accepted.id)
        self.assertEqual(status["state"], "accepted")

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
