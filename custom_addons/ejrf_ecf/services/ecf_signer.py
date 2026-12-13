import hashlib
from datetime import datetime, timedelta, timezone
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from signxml import XMLSigner, XMLVerifier
from signxml import methods
from signxml.exceptions import InvalidSignature
from lxml import etree

from odoo import models


class EjrfQASigner(models.AbstractModel):
    _name = "ejrf_ecf.qa_signer"
    _description = "Ephemeral e-CF QA signer"

    def sign(self, xml_text):
        private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        subject = x509.Name([
            x509.NameAttribute(NameOID.COMMON_NAME, "e-JRfacture QA TEST certificate"),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "e-JRfacture Development Only"),
        ])
        now = datetime.now(timezone.utc)
        certificate = (
            x509.CertificateBuilder()
            .subject_name(subject)
            .issuer_name(subject)
            .public_key(private_key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(minutes=5))
            .not_valid_after(now + timedelta(days=1))
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .sign(private_key, hashes.SHA256())
        )
        cert_pem = certificate.public_bytes(serialization.Encoding.PEM)
        key_pem = private_key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
        root = etree.fromstring(xml_text.encode("utf-8"))
        signer = XMLSigner(
            method=methods.enveloped,
            signature_algorithm="rsa-sha256",
            digest_algorithm="sha256",
            c14n_algorithm="http://www.w3.org/2001/10/xml-exc-c14n#",
        )
        signed = signer.sign(root, key=key_pem, cert=cert_pem)
        signed_xml = etree.tostring(signed, xml_declaration=True, encoding="utf-8").decode("utf-8")
        security_code = hashlib.sha256(signed_xml.encode("utf-8")).hexdigest()[:32].upper()
        return {
            "xml": signed_xml,
            "security_code": security_code,
            "hash": hashlib.sha256(signed_xml.encode("utf-8")).hexdigest(),
        }

    def verify(self, signed_xml):
        try:
            root = etree.fromstring(signed_xml.encode("utf-8"))
            cert_text = root.find(".//{http://www.w3.org/2000/09/xmldsig#}X509Certificate")
            if cert_text is None or not cert_text.text:
                return False
            import base64
            cert_der = base64.b64decode(cert_text.text)
            certificate = x509.load_der_x509_certificate(cert_der)
            XMLVerifier().verify(root, x509_cert=certificate)
            return True
        except (InvalidSignature, ValueError, TypeError):
            return False
