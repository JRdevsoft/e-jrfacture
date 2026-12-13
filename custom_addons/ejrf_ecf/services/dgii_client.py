import hashlib

from odoo import _, models


class EjrfMockDGIIClient(models.AbstractModel):
    _name = "ejrf_ecf.dgii_client"
    _description = "DGII service adapter"

    def mock(self):
        return self

    def send(self, move):
        material = "%s:%s:%s" % (move.id, move.ejrf_encf, move.ejrf_ecf_hash)
        track_id = "MOCK-" + hashlib.sha256(material.encode("utf-8")).hexdigest()[:24].upper()
        return {
            "track_id": track_id,
            "message": "Respuesta MOCK: documento recibido. No representa una aceptación real de DGII.",
        }

    def status(self, move):
        scenario = move.ejrf_ecf_mock_scenario
        if scenario == "conditional":
            return {
                "state": "conditional",
                "message": "Respuesta MOCK: aceptado condicionalmente. No representa una respuesta real de DGII.",
                "error": False,
            }
        if scenario == "reject":
            return {
                "state": "mock_rejected",
                "message": "Rechazo QA MOCK.",
                "error": "QA: falta información fiscal del receptor. Revisa el RNC antes de repetir.",
            }
        return {
            "state": "accepted",
            "message": "Respuesta MOCK: aceptado. No representa una aceptación real de DGII.",
            "error": False,
        }
