import base64
import binascii
import re
from io import BytesIO

from PIL import Image, UnidentifiedImageError

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError


_COLOR_PATTERN = re.compile(r"#[0-9A-Fa-f]{6}\Z")
_MAX_LOGO_SIZE = 4 * 1024 * 1024
_DEFAULT_PRIMARY_COLOR = "#2457D6"
_DEFAULT_SECONDARY_COLOR = "#0D9488"


class ResCompany(models.Model):
    _inherit = "res.company"

    ejrf_trade_name = fields.Char(string="Nombre comercial", size=120, copy=False)
    ejrf_short_description = fields.Char(string="Descripción del negocio", size=280, copy=False)
    ejrf_tagline = fields.Char(string="Mensaje breve", size=140, copy=False)
    ejrf_whatsapp = fields.Char(string="WhatsApp comercial", size=40, copy=False)
    ejrf_business_type = fields.Selection(
        [
            ("products", "Productos"),
            ("services", "Servicios"),
            ("both", "Productos y servicios"),
            ("retail", "Comercio minorista"),
            ("wholesale", "Mayorista y distribución"),
            ("restaurant", "Restaurante y alimentos"),
            ("professional", "Profesional independiente"),
            ("other", "Otra actividad"),
        ],
        string="Business Type",
        copy=False,
    )
    ejrf_capabilities = fields.Json(default=dict, copy=False)
    ejrf_onboarding_completed = fields.Boolean(default=False, copy=False)

    _ejrf_profile_fields = frozenset(
        {
            "ejrf_trade_name",
            "ejrf_short_description",
            "ejrf_tagline",
            "ejrf_whatsapp",
            "ejrf_business_type",
            "ejrf_capabilities",
            "ejrf_onboarding_completed",
        }
    )

    @api.model
    def _ejrf_business_types(self):
        return [
            {"key": "products", "label": _("Productos")},
            {"key": "services", "label": _("Servicios")},
            {"key": "both", "label": _("Productos y servicios")},
            {"key": "retail", "label": _("Comercio minorista")},
            {"key": "wholesale", "label": _("Mayorista y distribución")},
            {"key": "restaurant", "label": _("Restaurante y alimentos")},
            {"key": "professional", "label": _("Profesional independiente")},
            {"key": "other", "label": _("Otra actividad")},
        ]

    @api.model
    def _ejrf_capability_options(self):
        return [
            {"key": "fast_sales", "label": _("Venta rápida")},
            {"key": "quotations", "label": _("Preparar cotizaciones")},
            {"key": "orders", "label": _("Recibir pedidos")},
            {"key": "credit_sales", "label": _("Vender a crédito")},
            {"key": "inventory", "label": _("Controlar inventario")},
            {"key": "online_catalog", "label": _("Publicar un catálogo en Internet")},
            {"key": "online_sales", "label": _("Vender por Internet")},
            {"key": "multiple_branches", "label": _("Trabajar con varias sucursales")},
        ]

    @api.model
    def _ejrf_is_profile_admin(self):
        business_group = self.env.ref("ejrf_commerce.group_ejrf_administrator", raise_if_not_found=False)
        return self.env.su or self.env.user.has_group("base.group_system") or bool(business_group and self.env.user.has_group("ejrf_commerce.group_ejrf_administrator"))

    @api.model
    def _ejrf_check_profile_admin(self):
        if not self._ejrf_is_profile_admin():
            raise AccessError(_("Solo una persona administradora puede cambiar la configuración del negocio."))

    @api.model
    def _ejrf_clean_text(self, value, max_length, required=False):
        if not isinstance(value, str):
            raise ValidationError(_("Revisa el texto indicado."))
        value = value.strip()
        if required and not value:
            raise ValidationError(_("Completa el nombre comercial de tu negocio."))
        if len(value) > max_length:
            raise ValidationError(_("Uno de los textos supera el largo permitido."))
        return value or False

    @api.model
    def _ejrf_validate_color(self, value):
        if value in (None, False, ""):
            return False
        if not isinstance(value, str) or not _COLOR_PATTERN.fullmatch(value):
            raise ValidationError(_("Elige un color válido."))
        return value.upper()

    @api.model
    def _ejrf_validate_logo(self, value):
        if not isinstance(value, str) or len(value) > ((_MAX_LOGO_SIZE + 2) // 3) * 4:
            raise ValidationError(_("Elige una imagen de hasta 4 MB."))
        try:
            image_data = base64.b64decode(value, validate=True)
            if not image_data or len(image_data) > _MAX_LOGO_SIZE:
                raise ValidationError(_("Elige una imagen de hasta 4 MB."))
            with Image.open(BytesIO(image_data)) as image:
                if image.format not in {"PNG", "JPEG", "WEBP"}:
                    raise ValidationError(_("Usa un logo PNG, JPEG o WebP."))
                if image.width > 4096 or image.height > 4096 or image.width * image.height > 16_000_000:
                    raise ValidationError(_("Las dimensiones del logo son demasiado grandes."))
                image.verify()
        except (binascii.Error, OSError, ValueError, UnidentifiedImageError, Image.DecompressionBombError) as error:
            raise ValidationError(_("No pudimos leer esa imagen. Elige un archivo PNG, JPEG o WebP.")) from error
        return base64.b64encode(image_data).decode("ascii")

    @api.model
    def _ejrf_safe_color(self, value, fallback):
        return value.upper() if isinstance(value, str) and _COLOR_PATTERN.fullmatch(value) else fallback

    @api.model
    def _ejrf_contrast_color(self, color):
        red, green, blue = (int(color[index : index + 2], 16) / 255 for index in (1, 3, 5))

        def linearize(channel):
            return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4

        luminance = (
            0.2126 * linearize(red)
            + 0.7152 * linearize(green)
            + 0.0722 * linearize(blue)
        )
        return "#FFFFFF" if 1.05 / (luminance + 0.05) >= 4.5 else "#000000"

    @api.model
    def _ejrf_company_profile(self, company):
        stored_capabilities = company.ejrf_capabilities
        if not isinstance(stored_capabilities, dict):
            stored_capabilities = {}
        capability_keys = {item["key"] for item in self._ejrf_capability_options()}
        capabilities = {
            key: stored_capabilities.get(key) is True
            for key in capability_keys
        }
        return {
            "trade_name": company.ejrf_trade_name or company.name,
            "description": company.ejrf_short_description or "",
            "tagline": company.ejrf_tagline or "",
            "whatsapp": company.ejrf_whatsapp or "",
            "phone": company.phone or "",
            "business_type": company.ejrf_business_type or "",
            "capabilities": capabilities,
            "primary_color": self._ejrf_safe_color(company.primary_color, _DEFAULT_PRIMARY_COLOR),
            "secondary_color": self._ejrf_safe_color(company.secondary_color, _DEFAULT_SECONDARY_COLOR),
            "primary_contrast": self._ejrf_contrast_color(
                self._ejrf_safe_color(company.primary_color, _DEFAULT_PRIMARY_COLOR)
            ),
            "has_custom_logo": not company.uses_default_logo,
        }

    @api.model
    def ejrf_get_onboarding_state(self):
        company = self.env.company
        company.check_access("read")
        return {
            "company_id": company.id,
            "company_name": company.name,
            "onboarding_completed": company.ejrf_onboarding_completed,
            "can_configure": self._ejrf_is_profile_admin(),
            "profile": self._ejrf_company_profile(company),
            "business_types": self._ejrf_business_types(),
            "capability_options": self._ejrf_capability_options(),
        }

    @api.model
    def ejrf_save_onboarding(self, data):
        self._ejrf_check_profile_admin()
        company = self.env.company
        company.check_access("read")

        if not isinstance(data, dict):
            raise ValidationError(_("No pudimos leer la configuración. Revisa la información e inténtalo nuevamente."))

        allowed_keys = {
            "trade_name",
            "description",
            "tagline",
            "whatsapp",
            "business_type",
            "capabilities",
            "primary_color",
            "secondary_color",
            "logo_data",
        }
        if set(data) - allowed_keys:
            raise ValidationError(_("La configuración contiene información no válida."))

        business_type = data.get("business_type")
        valid_business_types = {item["key"] for item in self._ejrf_business_types()}
        if business_type not in valid_business_types:
            raise ValidationError(_("Elige el tipo de negocio que mejor te describe."))

        submitted_capabilities = data.get("capabilities")
        if not isinstance(submitted_capabilities, dict):
            raise ValidationError(_("Revisa las opciones de tu negocio e inténtalo nuevamente."))
        valid_capability_keys = {item["key"] for item in self._ejrf_capability_options()}
        if set(submitted_capabilities) - valid_capability_keys:
            raise ValidationError(_("Una de las opciones seleccionadas no es válida."))
        if any(type(value) is not bool for value in submitted_capabilities.values()):
            raise ValidationError(_("Revisa las opciones seleccionadas."))

        values = {
            "ejrf_trade_name": self._ejrf_clean_text(data.get("trade_name"), 120, required=True),
            "ejrf_short_description": self._ejrf_clean_text(data.get("description", ""), 280),
            "ejrf_tagline": self._ejrf_clean_text(data.get("tagline", ""), 140),
            "ejrf_whatsapp": self._ejrf_clean_text(data.get("whatsapp", ""), 40),
            "ejrf_business_type": business_type,
            "ejrf_capabilities": {
                key: submitted_capabilities.get(key, False)
                for key in valid_capability_keys
            },
            "ejrf_onboarding_completed": True,
            "primary_color": self._ejrf_validate_color(data.get("primary_color")),
            "secondary_color": self._ejrf_validate_color(data.get("secondary_color")),
        }
        logo_data = data.get("logo_data")
        if logo_data:
            values["logo"] = self._ejrf_validate_logo(logo_data)

        # Only the validated profile fields of the active, accessible company.
        company.sudo().write(values)
        return self.ejrf_get_onboarding_state()

    @api.model
    def ejrf_get_dashboard_data(self):
        state = self.ejrf_get_onboarding_state()
        company = self.env.company
        metrics = []
        Partner = self.env["res.partner"]
        if Partner.has_access("read"):
            contact_domain = [
                ("company_id", "in", [False, company.id]),
                ("active", "=", True),
            ]
            metrics.append(
                {
                    "key": "contacts",
                    "label": _("Contactos"),
                    "count": Partner.search_count(contact_domain),
                }
            )

        recent_activity = []
        if "sale.order" in self.env.registry.models:
            SaleOrder = self.env["sale.order"]
            if SaleOrder.has_access("read"):
                sale_domain = [("company_id", "=", company.id)]
                metrics.extend(
                    [
                        {
                            "key": "quotations",
                            "label": _("Cotizaciones"),
                            "count": SaleOrder.search_count(sale_domain + [("state", "in", ["draft", "sent"])]),
                        },
                        {
                            "key": "orders",
                            "label": _("Pedidos"),
                            "count": SaleOrder.search_count(sale_domain + [("state", "in", ["sale", "done"])]),
                        },
                    ]
                )
                recent_activity = [
                    {"name": order.name, "date": fields.Datetime.to_string(order.date_order), "state": order.state}
                    for order in SaleOrder.search(sale_domain, order="date_order desc", limit=3)
                ]

        if "account.move" in self.env.registry.models:
            Move = self.env["account.move"]
            if Move.has_access("read"):
                metrics.append(
                    {
                        "key": "invoices",
                        "label": _("Facturas"),
                        "count": Move.search_count(
                            [
                                ("company_id", "=", company.id),
                                ("move_type", "=", "out_invoice"),
                                ("state", "=", "posted"),
                            ]
                        ),
                    }
                )

        return {
            "profile": state["profile"],
            "metrics": metrics,
            "recent_activity": recent_activity,
        }

    @api.model_create_multi
    def create(self, vals_list):
        if any(self._ejrf_profile_fields.intersection(values) for values in vals_list):
            self._ejrf_check_profile_admin()
        return super().create(vals_list)

    def write(self, values):
        if self._ejrf_profile_fields.intersection(values):
            self._ejrf_check_profile_admin()
        return super().write(values)
