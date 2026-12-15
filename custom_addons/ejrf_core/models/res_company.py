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
_DEFAULT_SECONDARY_COLOR = "#7623C9"


class ResCompany(models.Model):
    _inherit = "res.company"

    ejrf_trade_name = fields.Char(string="Business name", size=120, copy=False)
    ejrf_short_description = fields.Char(string="Business description", size=280, copy=False)
    ejrf_tagline = fields.Char(string="Short message", size=140, copy=False)
    ejrf_whatsapp = fields.Char(string="Business WhatsApp", size=40, copy=False)
    ejrf_business_type = fields.Selection(
        [
            ("products", "Products"),
            ("services", "Services"),
            ("both", "Products and services"),
            ("retail", "Retail"),
            ("wholesale", "Wholesale and distribution"),
            ("restaurant", "Restaurant and food"),
            ("professional", "Independent professional"),
            ("other", "Other activity"),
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
            {"key": "products", "label": _("Products")},
            {"key": "services", "label": _("Services")},
            {"key": "both", "label": _("Products and services")},
            {"key": "retail", "label": _("Retail")},
            {"key": "wholesale", "label": _("Wholesale and distribution")},
            {"key": "restaurant", "label": _("Restaurant and food")},
            {"key": "professional", "label": _("Independent professional")},
            {"key": "other", "label": _("Other activity")},
        ]

    @api.model
    def _ejrf_capability_options(self):
        return [
            {"key": "fast_sales", "label": _("Quick sale")},
            {"key": "quotations", "label": _("Prepare quotes")},
            {"key": "orders", "label": _("Receive orders")},
            {"key": "credit_sales", "label": _("Sell on credit")},
            {"key": "inventory", "label": _("Track inventory")},
            {"key": "online_catalog", "label": _("Publish an online catalog")},
            {"key": "online_sales", "label": _("Sell online")},
            {"key": "multiple_branches", "label": _("Work with multiple branches")},
        ]

    @api.model
    def _ejrf_is_profile_admin(self):
        business_group = self.env.ref("ejrf_commerce.group_ejrf_administrator", raise_if_not_found=False)
        return self.env.su or self.env.user.has_group("base.group_system") or bool(business_group and self.env.user.has_group("ejrf_commerce.group_ejrf_administrator"))

    @api.model
    def _ejrf_check_profile_admin(self):
        if not self._ejrf_is_profile_admin():
            raise AccessError(_("Only an administrator can change business settings."))

    @api.model
    def _ejrf_clean_text(self, value, max_length, required=False):
        if not isinstance(value, str):
            raise ValidationError(_("Check the text you entered."))
        value = value.strip()
        if required and not value:
            raise ValidationError(_("Enter your business name."))
        if len(value) > max_length:
            raise ValidationError(_("One of the texts exceeds the allowed length."))
        return value or False

    @api.model
    def _ejrf_validate_color(self, value):
        if value in (None, False, ""):
            return False
        if not isinstance(value, str) or not _COLOR_PATTERN.fullmatch(value):
            raise ValidationError(_("Choose a valid color."))
        return value.upper()

    @api.model
    def _ejrf_validate_logo(self, value):
        if not isinstance(value, str) or len(value) > ((_MAX_LOGO_SIZE + 2) // 3) * 4:
            raise ValidationError(_("Choose an image up to 4 MB."))
        try:
            image_data = base64.b64decode(value, validate=True)
            if not image_data or len(image_data) > _MAX_LOGO_SIZE:
                raise ValidationError(_("Choose an image up to 4 MB."))
            with Image.open(BytesIO(image_data)) as image:
                if image.format not in {"PNG", "JPEG", "WEBP"}:
                    raise ValidationError(_("Use a PNG, JPEG or WebP logo."))
                if image.width > 4096 or image.height > 4096 or image.width * image.height > 16_000_000:
                    raise ValidationError(_("The logo dimensions are too large."))
                image.verify()
        except (binascii.Error, OSError, ValueError, UnidentifiedImageError, Image.DecompressionBombError) as error:
            raise ValidationError(_("Could not read the image. Choose a PNG, JPEG or WebP file.")) from error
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
            "email": company.email or "",
            "website": company.website or "",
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
            raise ValidationError(_("Could not read the settings. Check the details and try again."))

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
            "phone",
            "email",
            "website",
        }
        if set(data) - allowed_keys:
            raise ValidationError(_("The settings contain invalid information."))

        business_type = data.get("business_type")
        valid_business_types = {item["key"] for item in self._ejrf_business_types()}
        if business_type not in valid_business_types:
            raise ValidationError(_("Choose the type that best describes your business."))

        submitted_capabilities = data.get("capabilities")
        if not isinstance(submitted_capabilities, dict):
            raise ValidationError(_("Check your business options and try again."))
        valid_capability_keys = {item["key"] for item in self._ejrf_capability_options()}
        if set(submitted_capabilities) - valid_capability_keys:
            raise ValidationError(_("One of the selected options is invalid."))
        if any(type(value) is not bool for value in submitted_capabilities.values()):
            raise ValidationError(_("Check the selected options."))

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
        if company.name in {"My Company", "Your Company", "Mi empresa"}:
            values["name"] = values["ejrf_trade_name"]
        # Standard company contact fields, without exposing fiscal configuration.
        for key, maximum in (("phone", 40), ("email", 254), ("website", 255)):
            if key in data:
                values[key] = self._ejrf_clean_text(data[key], maximum)
        if values.get("email"):
            from odoo.tools import email_normalize
            if not email_normalize(values["email"]):
                raise ValidationError(_("Enter a valid email address."))
        if values.get("website") and not re.match(r"https?://[^\s/]+", values["website"]):
            raise ValidationError(_("Enter a website starting with https:// or http://."))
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
                    "label": _("Contacts"),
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
                            "label": _("Quotes"),
                            "count": SaleOrder.search_count(sale_domain + [("state", "in", ["draft", "sent"])]),
                        },
                        {
                            "key": "orders",
                            "label": _("Orders"),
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
                        "label": _("Invoices"),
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
