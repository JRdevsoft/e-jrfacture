import base64
import hashlib
from xml.etree import ElementTree as ET

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from odoo import models


class EjrfQASigner(models.AbstractModel):
    _name = "ejrf_ecf.qa_signer"
    _description = "Ephemeral e-CF QA signer"

    def sign(self, xml_text):
        private_key = Ed25519PrivateKey.generate()
        public_key = private_key.public_key()
        signature = private_key.sign(xml_text.encode("utf-8"))
        public_pem = public_key.public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo)

        root = ET.fromstring(xml_text)
        qa_signature = ET.SubElement(root, "EjrfQaSignature")
        ET.SubElement(qa_signature, "Algorithm").text = "Ed25519"
        ET.SubElement(qa_signature, "PublicKey").text = base64.b64encode(public_pem).decode("ascii")
        ET.SubElement(qa_signature, "Signature").text = base64.b64encode(signature).decode("ascii")
        security_code = hashlib.sha256(signature).hexdigest()[:32].upper()
        ET.SubElement(root, "EjrfQaSecurityCode").text = security_code
        ET.indent(root, space="  ")
        signed_xml = ET.tostring(root, encoding="utf-8", xml_declaration=True).decode("utf-8")
        return {
            "xml": signed_xml,
            "security_code": security_code,
            "hash": hashlib.sha256(signed_xml.encode("utf-8")).hexdigest(),
        }

    def verify(self, signed_xml):
        from cryptography.hazmat.primitives.serialization import load_pem_public_key

        root = ET.fromstring(signed_xml)
        qa_signature = root.find("EjrfQaSignature")
        if qa_signature is None:
            return False
        public_pem = base64.b64decode(qa_signature.find("PublicKey").text)
        signature = base64.b64decode(qa_signature.find("Signature").text)
        root.remove(qa_signature)
        security_node = root.find("EjrfQaSecurityCode")
        if security_node is not None:
            root.remove(security_node)
        ET.indent(root, space="  ")
        unsigned_xml = ET.tostring(root, encoding="utf-8", xml_declaration=True).decode("utf-8")
        public_key = load_pem_public_key(public_pem)
        try:
            public_key.verify(signature, unsigned_xml.encode("utf-8"))
            return True
        except Exception:
            return False
