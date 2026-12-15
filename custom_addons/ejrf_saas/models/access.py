import re
from datetime import date

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError
from odoo.tools import format_date


_INTERNAL = object()  # Identity checked; a JSON context flag cannot impersonate it.
_STATES = [("TRIAL", "Trial"), ("ACTIVE", "Active"), ("TRIAL_EXPIRED", "Trial expired"), ("SUSPENDED", "Suspended")]


class SaasAccess(models.Model):
    _name = "ejrf.saas.access"
    _description = "Tenant commercial access"
    _rec_name = "business_name"

    singleton = fields.Integer(default=1, required=True, readonly=True)
    business_name = fields.Char(compute="_compute_business")
    owner_id = fields.Many2one("res.users", readonly=True, ondelete="restrict")
    status = fields.Selection(_STATES, required=True, default="ACTIVE", readonly=True)
    access_type = fields.Selection([("trial", "Trial"), ("active", "Active customer")], required=True, default="active", readonly=True)
    trial_start = fields.Date(readonly=True)
    trial_end = fields.Date(readonly=True)
    activated_at = fields.Datetime(readonly=True)
    suspended_at = fields.Datetime(readonly=True)
    reason = fields.Char(readonly=True, size=500)
    days_remaining = fields.Integer(compute="_compute_remaining")
    event_ids = fields.One2many("ejrf.saas.event", "access_id", readonly=True)
    _one_access = models.Constraint("UNIQUE(singleton)", "Only one commercial access record is allowed per database.")
    _singleton_key = models.Constraint("CHECK(singleton = 1)", "Invalid commercial access record.")

    @api.depends_context("company")
    def _compute_business(self):
        for record in self:
            record.business_name = self.env.company.ejrf_trade_name or self.env.company.name

    @api.depends("trial_end", "access_type")
    def _compute_remaining(self):
        today = self._today()
        for record in self:
            record.days_remaining = max((record.trial_end - today).days, 0) if record.trial_end else 0

    @api.model
    def _today(self):
        # Contract dates use the business jurisdiction, independent of user/browser timezone.
        return fields.Date.context_today(self.with_context(tz="America/Santo_Domingo"))

    @api.model
    def _operator(self):
        if not self.env.su and not (self.env.user.has_group("ejrf_saas.group_saas_operator") and self.env.user.has_group("base.group_system")):
            raise AccessError(_("Only the authorized SaaS operator can manage commercial access."))

    @api.model
    def _current(self, lock=None):
        record = self.sudo().search([("singleton", "=", 1)], limit=1)
        if not record:
            raise ValidationError(_("Commercial access needs attention. Contact the e-JRfacture administrator."))
        if lock:
            record.flush_recordset()
            # Shared locks on business writes serialize with lifecycle transitions.
            suffix = " FOR UPDATE" if lock == "update" else " FOR SHARE"
            self.env.cr.execute("SELECT id FROM ejrf_saas_access WHERE id = %s" + suffix, [record.id])
            record.invalidate_recordset()
        return record

    @api.model
    def _initialize_access(self):
        self._operator()
        if not self.sudo().search_count([]):
            owners = self.env["res.users"].sudo().search([("group_ids", "in", self.env.ref("ejrf_commerce.group_ejrf_administrator").ids), ("company_ids", "=", self.env.company.id)], order="id desc", limit=20)
            owner = owners.filtered(lambda user: not user.has_group("base.group_system"))[:1]
            self.sudo().with_context(_ejrf_saas_internal=_INTERNAL).create({"status": "ACTIVE", "access_type": "active", "activated_at": fields.Datetime.now(), "owner_id": owner.id or False})

    @api.model_create_multi
    def create(self, values_list):
        if self.env.context.get("_ejrf_saas_internal") is not _INTERNAL:
            raise AccessError(_("Use the commercial access actions."))
        return super().create(values_list)

    def write(self, values):
        if self.env.context.get("_ejrf_saas_internal") is not _INTERNAL:
            raise AccessError(_("Use the commercial access actions."))
        return super().write(values)

    def unlink(self):
        raise AccessError(_("Commercial access and its history cannot be deleted."))

    @api.constrains("status", "access_type", "trial_start", "trial_end")
    def _validate_period(self):
        for record in self:
            if record.status in ("TRIAL", "TRIAL_EXPIRED") and record.access_type != "trial":
                raise ValidationError(_("The access type does not match the commercial state."))
            if record.status == "ACTIVE" and record.access_type != "active":
                raise ValidationError(_("The access type does not match the commercial state."))
            if record.access_type == "trial" and (not record.trial_start or not record.trial_end):
                raise ValidationError(_("Enter the trial start and end dates."))
            if record.trial_start and record.trial_end and record.trial_end < record.trial_start:
                raise ValidationError(_("The end date cannot be before the start date."))

    @api.model
    def _parse_date(self, value):
        if not isinstance(value, (str, date)) or isinstance(value, bool):
            raise ValidationError(_("Enter a valid date in YYYY-MM-DD format."))
        if isinstance(value, str) and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            raise ValidationError(_("Enter a valid date in YYYY-MM-DD format."))
        try:
            parsed = fields.Date.to_date(value)
        except (TypeError, ValueError, OverflowError) as error:
            raise ValidationError(_("Enter a valid date in YYYY-MM-DD format.")) from error
        if not parsed:
            raise ValidationError(_("Enter a valid date in YYYY-MM-DD format."))
        return parsed

    def _effective_status(self):
        self.ensure_one()
        if self.status == "TRIAL" and self.trial_end and self._today() > self.trial_end:
            return "TRIAL_EXPIRED"
        return self.status

    def _presentation(self, public=False):
        self.ensure_one()
        today = self._today()
        status = self._effective_status()
        not_started = status == "TRIAL" and self.trial_start > today
        limited = status in ("TRIAL_EXPIRED", "SUSPENDED") or not_started
        if public:
            return {"limited": limited, "message": _("This business is not receiving orders or quote requests right now. You can still browse the catalog and view your documents.") if limited else ""}
        blocked = _("This business's trial has ended. Contact the e-JRfacture administrator to continue using commercial features.")
        if status == "SUSPENDED":
            blocked = _("Commercial features are temporarily paused. Contact the e-JRfacture administrator to reactivate access.")
        end_display = format_date(self.env, self.trial_end, date_format="long") if self.trial_end else ""
        remaining = max((self.trial_end - today).days, 0) if self.trial_end else 0
        level, message = "info", ""
        if status == "TRIAL":
            if not_started:
                message = _("Your trial starts on %s.", format_date(self.env, self.trial_start, date_format="long"))
                blocked = message
            elif remaining == 0:
                message, level = _("Your trial ends today."), "urgent"
            elif remaining == 1:
                message, level = _("Your trial ends tomorrow."), "urgent"
            elif remaining <= 3:
                message, level = _("Your trial ends soon."), "warning"
            elif remaining <= 7:
                message, level = _("Your trial ends in %s days.", remaining), "warning"
            else:
                message = _("Trial period — %s days remaining.", remaining)
            message += " " + _("Your trial ends on %s.", end_display)
        elif limited:
            message, level = blocked, "urgent"
            if self.access_type == "trial" and end_display:
                message += " " + _("Trial end date: %s.", end_display)
        return {"status": status, "access_type": self.access_type, "trial_start": fields.Date.to_string(self.trial_start),
                "trial_end": fields.Date.to_string(self.trial_end), "end_display": end_display, "days_remaining": remaining,
                "limited": limited, "message": message, "blocked_message": blocked, "level": level}

    @api.model
    def _public_status(self):
        return self._current()._presentation(public=True)

    @api.model
    def ejrf_get_access_status(self):
        if not self.env.user._is_internal():
            raise AccessError(_("This information is for the business team only."))
        result = self._current()._presentation()
        result["show_notice"] = result["limited"] or (result["status"] == "TRIAL" and self.env.user.has_group("ejrf_commerce.group_ejrf_administrator"))
        return result

    @api.model
    def _check_operation(self, public=False):
        if not self.env.registry.ready:
            return  # Registry bootstrap, never controlled by an RPC context flag.
        record = self._current(lock="share")
        status = record._presentation()
        if status["limited"]:
            raise ValidationError(record._presentation(public=True)["message"] if public else status["blocked_message"])

    @api.model
    def ejrf_change_access(self, action, values=None):
        self._operator()
        if action not in {"trial", "extend", "activate", "suspend", "resume_trial"}:
            raise ValidationError(_("Choose an available commercial access action."))
        values = {} if values is None else values
        if not isinstance(values, dict) or set(values) - {"trial_start", "trial_end", "reason"}:
            raise ValidationError(_("Check the commercial access details."))
        record = self._current(lock="update")
        reason = values.get("reason", "")
        if not isinstance(reason, str) or len(reason) > 500:
            raise ValidationError(_("Enter a reason of up to 500 characters."))
        update = {"reason": reason.strip() or False}
        if action == "activate":
            if set(values) - {"reason"}:
                raise ValidationError(_("Active customers do not require trial dates."))
            update.update(status="ACTIVE", access_type="active", activated_at=fields.Datetime.now())
        elif action == "suspend":
            if set(values) - {"reason"}:
                raise ValidationError(_("Suspension does not change trial dates."))
            update.update(status="SUSPENDED", suspended_at=fields.Datetime.now())
        else:
            if action == "extend" and record.status not in ("TRIAL", "TRIAL_EXPIRED"):
                raise ValidationError(_("Only an existing trial can be extended."))
            if action == "resume_trial" and record.status != "SUSPENDED":
                raise ValidationError(_("Only suspended access can be reactivated as a trial."))
            start = self._parse_date(values.get("trial_start") or record.trial_start or self._today())
            end = self._parse_date(values.get("trial_end"))
            if end < start:
                raise ValidationError(_("The end date cannot be before the start date."))
            if end < self._today():
                raise ValidationError(_("The trial end date must be today or a future date."))
            if action == "extend" and record.trial_end and end <= record.trial_end:
                raise ValidationError(_("Choose an end date later than the current trial end date."))
            update.update(status="TRIAL", access_type="trial", trial_start=start, trial_end=end)
        record._transition(update, action)
        return record._presentation()

    def _transition(self, values, action, reason=None):
        self.ensure_one()
        old = {"status": self.status, "trial_start": self.trial_start, "trial_end": self.trial_end}
        if all(self[key] == value for key, value in values.items()):
            return False
        actor = self.env.user.id
        self.with_context(_ejrf_saas_internal=_INTERNAL).write(values)
        self.env["ejrf.saas.event"].sudo().with_context(_ejrf_saas_internal=_INTERNAL).create({
            "access_id": self.id, "tenant": self.env.cr.dbname, "action": action, "actor_id": actor,
            "old_status": old["status"], "new_status": self.status,
            "old_end": old["trial_end"], "new_end": self.trial_end,
            "old_start": old["trial_start"], "new_start": self.trial_start,
            "reason": reason if reason is not None else self.reason,
        })
        if "ejrf.notification.outbox" in self.env:
            event_type = {
                "activate": "TENANT_ACTIVATED",
                "suspend": "TENANT_SUSPENDED",
                "resume_trial": "TENANT_REACTIVATED",
            }.get(action)
            if event_type:
                owner = self.owner_id or self.env.company.partner_id
                recipient = owner.email if hasattr(owner, "email") and owner.email else False
                if recipient:
                    self.env["ejrf.notification.outbox"].sudo().ejrf_enqueue(
                        event_type,
                        recipient,
                        {"business_name": self.business_name, "status": self.status,
                         "trial_end": fields.Date.to_string(self.trial_end) if self.trial_end else False},
                        locale=(owner.lang or "es_ES"),
                        idempotency_key="{}:{}:{}:{}".format(self.env.cr.dbname, event_type, self.id, fields.Datetime.now().isoformat()),
                    )
        return True

    @api.model
    def _cron_expire_trial(self):
        record = self._current(lock="update")
        if record.status == "TRIAL" and self._today() > record.trial_end:
            return record._transition({"status": "TRIAL_EXPIRED"}, "expire", reason=_("Scheduled trial expiration"))
        return False

    @api.model
    def ejrf_run_expiry_scheduler(self):
        self._operator()
        self.env.ref("ejrf_saas.cron_expire_trial").method_direct_trigger()
        return self._current()._presentation()

    @api.model
    def ejrf_qa_backdate_trial(self, end_date):
        self._operator()
        if not re.fullmatch(r"ejrf_qa_[a-z0-9_]+", self.env.cr.dbname):
            raise AccessError(_("Controlled backdating is available only in QA databases."))
        record = self._current(lock="update")
        end = self._parse_date(end_date)
        if record.access_type != "trial" or end >= self._today():
            raise ValidationError(_("QA expiration requires an existing trial and a past end date."))
        record._transition({"status": "TRIAL", "trial_start": min(record.trial_start, end), "trial_end": end}, "qa_backdate", reason=_("Controlled QA expiration test"))
        return record._presentation()

    def action_open_change(self):
        self._operator()
        self.ensure_one()
        return {"type": "ir.actions.act_window", "res_model": "ejrf.saas.change", "view_mode": "form", "target": "new"}


class SaasEvent(models.Model):
    _name = "ejrf.saas.event"
    _description = "Commercial access history"
    _order = "id desc"
    access_id = fields.Many2one("ejrf.saas.access", required=True, ondelete="restrict")
    tenant = fields.Char(required=True, readonly=True)
    action = fields.Char(required=True, readonly=True)
    actor_id = fields.Many2one("res.users", required=True, readonly=True, ondelete="restrict")
    old_status = fields.Selection(_STATES, readonly=True)
    new_status = fields.Selection(_STATES, readonly=True)
    old_start = fields.Date(readonly=True)
    new_start = fields.Date(readonly=True)
    old_end = fields.Date(readonly=True)
    new_end = fields.Date(readonly=True)
    reason = fields.Char(readonly=True)

    @api.model_create_multi
    def create(self, values_list):
        if self.env.context.get("_ejrf_saas_internal") is not _INTERNAL:
            raise AccessError(_("Commercial access history is generated by access actions only."))
        return super().create(values_list)

    def write(self, values):
        raise AccessError(_("Commercial access history cannot be changed."))

    def unlink(self):
        raise AccessError(_("Commercial access history cannot be deleted."))


class SaasChange(models.TransientModel):
    _name = "ejrf.saas.change"
    _description = "Change commercial access"
    action = fields.Selection([("extend", "Extend trial"), ("trial", "Set custom trial"), ("activate", "Activate customer"),
                               ("suspend", "Suspend"), ("resume_trial", "Reactivate trial")], required=True, default="extend")
    trial_start = fields.Date()
    trial_end = fields.Date()
    reason = fields.Char(size=500)

    def action_apply(self):
        self.ensure_one()
        self.env["ejrf.saas.access"]._operator()
        values = {"reason": self.reason or ""}
        if self.action in ("trial", "extend", "resume_trial"):
            values["trial_end"] = fields.Date.to_string(self.trial_end)
            if self.trial_start:
                values["trial_start"] = fields.Date.to_string(self.trial_start)
        self.env["ejrf.saas.access"].ejrf_change_access(self.action, values)
        return {"type": "ir.actions.act_window_close"}
