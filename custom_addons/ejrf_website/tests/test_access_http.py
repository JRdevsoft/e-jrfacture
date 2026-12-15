import re

from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install")
class TestEjrfBrandingHttp(HttpCase):
    def url_open(self, *args, **kwargs):
        # Cold QWeb compilation on this Windows environment exceeds the native
        # 12-second HttpCase request default; assertions still exercise real HTTP.
        kwargs.setdefault("timeout", 60)
        return super().url_open(*args, **kwargs)

    def setUp(self):
        super().setUp()
        self.opener.cookies.set("frontend_lang", "es_ES")

    def test_public_pages_login_and_closed_signup(self):
        for path in ("/ejrfacture", "/acerca-de", "/contacto", "/web/login", "/web/reset_password", "/negocio", "/tienda"):
            response = self.url_open(path)
            self.assertEqual(response.status_code, 200, path)
            for placeholder in ("Your Logo", "555-555", "Lorem Ipsum", ">Shop<", ">Sign in<"):
                self.assertNotIn(placeholder, response.text)
        about = self.url_open("/acerca-de").text
        self.assertIn("José Rijo", about)
        login = self.url_open("/web/login")
        self.assertIn("Bienvenido a e-JRfacture", login.text)
        self.assertNotIn("José Rijo", login.text)
        self.assertNotIn('href="/web/signup', login.text)
        self.assertEqual(self.url_open("/web/signup").status_code, 404)
        self.assertEqual(self.url_open("/web/signup", data={"name": "Blocked"}).status_code, 400)
        token = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', login.text)[1]
        failure = self.url_open("/web/login", data={"csrf_token": token, "login": "absent@example.test", "password": "invalid", "type": "password"})
        self.assertIn("El correo o la contraseña no son correctos.", failure.text)
        self.assertNotIn("Access Denied", failure.text)

    def test_customer_login_and_access_request_are_separate(self):
        customer = self.url_open("/mi-cuenta")
        self.assertEqual(customer.status_code, 200)
        self.assertIn("Acceso de cliente", customer.text)
        self.assertIn("Mi cuenta", customer.text)
        self.assertNotIn("Gestiona tus ventas", customer.text)
        access = self.url_open("/mi-cuenta/solicitar")
        self.assertEqual(access.status_code, 200)
        self.assertNotIn('action="/web/signup"', access.text)

    def test_english_uses_standard_website_language(self):
        response = self.url_open("/en/ejrfacture")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Sell, invoice and manage your business without complications.", response.text)
