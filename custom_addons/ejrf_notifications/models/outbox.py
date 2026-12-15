import hashlib
import hmac
import json
import re
import requests
import uuid
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError


STATES = [
    ("PENDING", "Pending"),
    ("PROCESSING", "Processing"),
    ("ACCEPTED_BY_TRANSPORT", "Accepted by transport"),
    ("FAILED", "Failed"),
    ("CANCELLED", "Cancelled"),
    ("EXPIRED", "Expired"),
]


class EjrfNotificationOutbox(models.Model):
    _name = "ejrf.notification.outbox"
    _description = "Notification outbox"
    _order = "create_date desc, id desc"

    event_id = fields.Char(required=True, readonly=True, copy=False, default=lambda self: str(uuid.uuid4()))
    event_type = fields.Selection([
        ("OWNER_INVITATION", "Owner invitation"),
        ("EMPLOYEE_INVITATION", "Employee invitation"),
        ("PORTAL_INVITATION", "Portal invitation"),
        ("PASSWORD_RESET", "Password reset"),
        ("ORDER_RECEIVED", "Order received"),
        ("QUOTE_REQUEST_RECEIVED", "Quote request received"),
        ("QUOTE_READY", "Quote ready"),
        ("INVOICE_READY", "Invoice ready"),
        ("PAYMENT_REGISTERED", "Payment registered"),
        ("RECEIVABLE_REMINDER", "Receivable reminder"),
        ("TRIAL_ENDING_7_DAYS", "Trial ending in 7 days"),
        ("TRIAL_ENDING_3_DAYS", "Trial ending in 3 days"),
        ("TRIAL_ENDING_1_DAY", "Trial ending in 1 day"),
        ("TRIAL_EXPIRED", "Trial expired"),
        ("TENANT_ACTIVATED", "Tenant activated"),
        ("TENANT_SUSPENDED", "Tenant suspended"),
        ("TENANT_REACTIVATED", "Tenant reactivated"),
    ], required=True, readonly=True)
    company_id = fields.Many2one("res.company", required=True, readonly=True, default=lambda self: self.env.company)
    recipient = fields.Char(required=True, readonly=True)
    locale = fields.Selection([("es_ES", "Español"), ("en_US", "English")], required=True, readonly=True, default="es_ES")
    subject = fields.Char(required=True, readonly=True)
    payload_json = fields.Text(required=True, readonly=True)
    idempotency_key = fields.Char(required=True, readonly=True, copy=False)
    status = fields.Selection(STATES, required=True, readonly=True, default="PENDING")
    attempt_count = fields.Integer(required=True, readonly=True, default=0)
    next_attempt_at = fields.Datetime(readonly=True, default=fields.Datetime.now)
    sent_to_transport_at = fields.Datetime(readonly=True)
    last_error = fields.Char(readonly=True)
    expiration_at = fields.Datetime(readonly=True)
    event_ids = fields.One2many("ejrf.notification.event", "outbox_id", readonly=True)

    _notification_idempotency = models.Constraint(
        "UNIQUE(idempotency_key)", "A notification idempotency key must be unique."
    )

    def write(self, values):
        if not self.env.context.get("_ejrf_notification_internal"):
            allowed = set(values) <= {"status", "attempt_count", "next_attempt_at", "sent_to_transport_at", "last_error"}
            if not allowed:
                raise AccessError(_("Notification payloads cannot be edited."))
        return super().write(values)

    def unlink(self):
        raise AccessError(_("Notifications cannot be deleted; cancel them instead."))

    @api.model
    def ejrf_enqueue(self, event_type, recipient, payload, locale="es_ES", subject=None, idempotency_key=None, expiration_at=None):
        if not isinstance(recipient, str) or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", recipient):
            raise ValidationError(_("Enter a valid notification recipient."))
        if not isinstance(payload, dict):
            raise ValidationError(_("The notification payload is invalid."))
        forbidden = {"password", "password_hash", "cookie", "session", "secret", "secret_key"}
        if any(key.lower() in forbidden for key in payload):
            raise ValidationError(_("Sensitive values cannot be included in notifications."))
        key = idempotency_key or "{}:{}:{}".format(self.env.cr.dbname, event_type, recipient)
        existing = self.sudo().search([("idempotency_key", "=", key)], limit=1)
        if existing:
            return existing
        locale = locale if locale in ("es_ES", "en_US") else "es_ES"
        if subject is None:
            subject = "e-JRfacture"
        return self.sudo().with_context(_ejrf_notification_internal=True).create({
            "event_type": event_type,
            "company_id": self.env.company.id,
            "recipient": recipient,
            "locale": locale,
            "subject": subject[:180],
            "payload_json": json.dumps(payload, ensure_ascii=False, sort_keys=True),
            "idempotency_key": key,
            "status": "PENDING",
            "next_attempt_at": fields.Datetime.now(),
            "expiration_at": expiration_at,
        })

    @api.model
    def ejrf_reject_sensitive_payload(self, payload):
        encoded = json.dumps(payload)
        if re.search(r"(password|cookie|session|secret)", encoded, re.I):
            raise ValidationError(_("Sensitive values cannot be included in notifications."))
        return True

    def ejrf_process_one(self):
        self.ensure_one()
        if self.status in ("ACCEPTED_BY_TRANSPORT", "CANCELLED", "EXPIRED"):
            return self.status
        if self.expiration_at and fields.Datetime.now() > self.expiration_at:
            self.sudo().with_context(_ejrf_notification_internal=True).write({"status": "EXPIRED", "last_error": "Expired"})
            self._audit("EXPIRED")
            return "EXPIRED"
        if self.next_attempt_at and fields.Datetime.now() < self.next_attempt_at:
            return self.status
        max_attempts = int(self.env["ir.config_parameter"].sudo().get_str("ejrf.notification.max_attempts") or "6")
        if self.attempt_count >= max_attempts:
            self.sudo().with_context(_ejrf_notification_internal=True).write({"status": "FAILED", "last_error": "Maximum retry attempts reached"})
            self._audit("FAILED")
            return "FAILED"
        self.sudo().with_context(_ejrf_notification_internal=True).write({"status": "PROCESSING"})
        self._audit("PROCESSING")
        payload = json.loads(self.payload_json)
        body = {
            "event_id": self.event_id,
            "event_type": self.event_type,
            "locale": self.locale,
            "recipient": {"email": self.recipient},
            "data": payload,
        }
        transport = self.env["ir.config_parameter"].sudo().get_str("ejrf.notification.transport") or "mock"
        try:
            if transport == "n8n":
                result = self._send_n8n(body)
            else:
                result = "accepted"
            if result == "accepted":
                now = fields.Datetime.now()
                self.sudo().with_context(_ejrf_notification_internal=True).write({
                    "status": "ACCEPTED_BY_TRANSPORT",
                    "attempt_count": self.attempt_count + 1,
                    "sent_to_transport_at": now,
                    "last_error": False,
                })
                self._audit("ACCEPTED_BY_TRANSPORT")
                return "ACCEPTED_BY_TRANSPORT"
        except requests.Timeout:
            error = "Timeout"
            http_status = None
            should_retry = True
            permanent = False
        except requests.RequestException as exc:
            error = "Transport connection error"
            http_status = getattr(getattr(exc, "response", None), "status_code", None)
            should_retry = http_status in (429, 500, 502, 503, 504)
            permanent = http_status is not None and 400 <= http_status < 500 and http_status != 429
        attempts = self.attempt_count + 1
        status = "FAILED" if (permanent or attempts >= max_attempts) else "PENDING"
        delay = [1, 5, 15, 60, 240, 480][min(attempts - 1, 5)]
        values = {
            "status": status,
            "attempt_count": attempts,
            "next_attempt_at": fields.Datetime.now() + timedelta(minutes=delay),
            "last_error": error if http_status is None else "{} HTTP {}".format(error, http_status),
        }
        self.sudo().with_context(_ejrf_notification_internal=True).write(values)
        self._audit(status)
        return status

    def _send_n8n(self, body):
        url = (self.env["ir.config_parameter"].sudo().get_str("ejrf.n8n.webhook_url") or "").strip()
        secret = self.env["ir.config_parameter"].sudo().get_str("ejrf.n8n.webhook_secret") or ""
        if not url or not secret:
            raise requests.Timeout("n8n transport is not configured")
        timestamp = str(int(fields.Datetime.now().timestamp()))
        canonical = "{}.{}.{}".format(timestamp, body["event_id"], self.idempotency_key)
        signature = hmac.new(secret.encode("utf-8"), canonical.encode("utf-8"), hashlib.sha256).hexdigest()
        timeout = int(self.env["ir.config_parameter"].sudo().get_str("ejrf.notification.timeout_seconds") or "10")
        response = requests.post(url, json={**body, "timestamp": timestamp, "idempotency_key": self.idempotency_key,
                                            "signature": "sha256=" + signature}, timeout=max(min(timeout, 30), 1), headers={"Content-Type": "application/json"})
        if 200 <= response.status_code < 300:
            return "accepted"
        if response.status_code == 429 or response.status_code >= 500:
            raise requests.RequestException("Retryable HTTP status", response=response)
        raise requests.RequestException("Permanent HTTP status", response=response)

    def _audit(self, state):
        self.env["ejrf.notification.event"].sudo().with_context(_ejrf_notification_internal=True).create({
            "outbox_id": self.id,
            "state": state,
            "attempt": self.attempt_count,
            "error": self.last_error,
        })

    @api.model
    def ejrf_admin_retry(self, outbox_id):
        self._notification_admin()
        record = self.browse(int(outbox_id)).exists()
        if not record:
            raise ValidationError(_("Select a valid notification."))
        record.with_context(_ejrf_notification_internal=True).write({
            "status": "PENDING", "attempt_count": 0, "next_attempt_at": fields.Datetime.now(), "last_error": False,
        })
        record._audit("PENDING")
        return record.status

    @api.model
    def ejrf_admin_cancel(self, outbox_id):
        self._notification_admin()
        record = self.browse(int(outbox_id)).exists()
        if not record:
            raise ValidationError(_("Select a valid notification."))
        record.with_context(_ejrf_notification_internal=True).write({"status": "CANCELLED", "last_error": False})
        record._audit("CANCELLED")
        return record.status

    @api.model
    def ejrf_admin_list(self, limit=100):
        self._notification_admin()
        records = self.search([("company_id", "=", self.env.company.id)], limit=min(max(int(limit), 1), 500),
                              order="create_date desc")
        return [{
            "id": r.id, "date": fields.Datetime.to_string(r.create_date), "event_type": r.event_type,
            "recipient": self._mask_recipient(r.recipient), "status": r.status, "attempt_count": r.attempt_count,
            "next_attempt_at": fields.Datetime.to_string(r.next_attempt_at) if r.next_attempt_at else False,
            "last_error": r.last_error or "",
        } for r in records]

    @api.model
    def _notification_admin(self):
        if not self.env.user.has_group("ejrf_notifications.group_notification_admin") and not self.env.user.has_group("base.group_system"):
            raise AccessError(_("Only authorized notification administrators can manage the outbox."))

    @api.model
    def _mask_recipient(self, recipient):
        if "@" not in recipient:
            return "***"
        name, domain = recipient.rsplit("@", 1)
        return (name[:2] + "***@" + domain) if name else "***@" + domain

    @api.model
    def _cron_process(self):
        records = self.search([("status", "in", ("PENDING", "FAILED")), ("next_attempt_at", "<=", fields.Datetime.now())],
                              limit=50, order="next_attempt_at asc")
        for record in records:
            record._audit("CRON")
            record.ejrf_process_one()
        return True

    @api.model
    def _cron_trial_notifications(self):
        if "ejrf.saas.access" not in self.env:
            return True
        Access = self.env["ejrf.saas.access"].sudo()
        record = Access._current()
        presentation = record._presentation()
        if presentation["status"] != "TRIAL":
            return True
        remaining = presentation["days_remaining"]
        event_type = {7: "TRIAL_ENDING_7_DAYS", 3: "TRIAL_ENDING_3_DAYS", 1: "TRIAL_ENDING_1_DAY"}.get(remaining)
        if not event_type:
            if remaining == 0:
                event_type = "TRIAL_ENDING_1_DAY"
        if not event_type:
            return True
        owner = record.owner_id
        if not owner or not owner.email:
            return True
        return bool(self.sudo().ejrf_enqueue(
            event_type,
            owner.email,
            {"business_name": record.business_name, "trial_end": presentation["trial_end"],
             "trial_end_display": presentation["end_display"], "days_remaining": remaining},
            locale=owner.lang if owner.lang in ("es_ES", "en_US") else "es_ES",
            idempotency_key="{}:{}:{}:{}".format(self.env.cr.dbname, event_type, record.trial_end, record.id),
        ))

    @api.model
    def ejrf_send_receivable_reminder(self, move_id):
        if not self.env.user.has_group("ejrf_commerce.group_ejrf_billing") and not self.env.user.has_group("base.group_system"):
            raise AccessError(_("Only authorized billing administrators can send receivable reminders."))
        move = self.env["account.move"].browse(int(move_id)).exists()
        if not move or move.move_type != "out_invoice" or move.payment_state in ("paid", "reversed"):
            raise ValidationError(_("Select an open sales invoice."))
        if not move.partner_id.email:
            raise ValidationError(_("The customer must have an email address."))
        locale = move.partner_id.lang if move.partner_id.lang in ("es_ES", "en_US") else "es_ES"
        return self.sudo().ejrf_enqueue(
            "RECEIVABLE_REMINDER", move.partner_id.email,
            {"customer_name": move.partner_id.name, "business_name": move.company_id.name,
             "document_number": move.name, "amount_due": move.amount_residual,
             "due_date": fields.Date.to_string(move.invoice_date_due) if move.invoice_date_due else False,
             "portal_url": move.get_base_url() + "/my/invoices/" + str(move.id)},
            locale=locale,
            idempotency_key="{}:RECEIVABLE_REMINDER:{}:manual:{}".format(self.env.cr.dbname, move.id, fields.Date.today()),
        )


class EjrfNotificationEvent(models.Model):
    _name = "ejrf.notification.event"
    _description = "Notification audit event"
    _order = "create_date desc"

    outbox_id = fields.Many2one("ejrf.notification.outbox", required=True, readonly=True, ondelete="cascade")
    state = fields.Char(required=True, readonly=True)
    attempt = fields.Integer(required=True, readonly=True, default=0)
    error = fields.Char(readonly=True)

    @api.model_create_multi
    def create(self, values_list):
        if not self.env.context.get("_ejrf_notification_internal"):
            raise AccessError(_("Notification audit events are generated only by the notification system."))
        return super().create(values_list)

    def write(self, values):
        raise AccessError(_("Notification audit events cannot be changed."))

    def unlink(self):
        raise AccessError(_("Notification audit events cannot be deleted."))
