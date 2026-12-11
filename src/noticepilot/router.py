from __future__ import annotations

import hashlib

from .eligibility import evaluate
from .models import NoticeDecision
from .safety import mask_sensitive


class NoticeRouter:
    def __init__(self, db, profile, sheets, calendar, telegram, audit):
        self.db = db
        self.profile = profile
        self.sheets = sheets
        self.calendar = calendar
        self.telegram = telegram
        self.audit = audit
        self.last_action = "none"

    def route(self, message_id: str, notice, prompt_injection: bool = False) -> str:
        source_key = hashlib.sha256(f"{notice.category.value}|{notice.title.strip().lower()}|{(notice.company or '').strip().lower()}".encode()).hexdigest()
        fingerprint = hashlib.sha256(notice.model_dump_json().encode()).hexdigest()
        existing = self.db.get_notice_by_source(source_key)
        if not existing:
            existing = self.db.get_notice(message_id)
        if existing and existing["fingerprint"] == fingerprint:
            self.db.mark_processed(message_id, existing["status"] or "duplicate", notice.model_dump(mode="json"))
            self.audit.record("duplicate", message_id=message_id, source_key=source_key)
            self.last_action = "none"
            return "duplicate"

        if prompt_injection:
            notice_id = self.db.save_pending(message_id, notice.model_dump(mode="json"), "Prompt injection detected")
            self.telegram.send_sync(mask_sensitive(f"Approval required for notice {notice_id}: prompt injection or instruction-like content was detected. Reply Approve, Edit, or Reject."))
            self.db.mark_processed(message_id, "pending", notice.model_dump(mode="json"))
            self.audit.record("pending", message_id=message_id, reason="prompt_injection")
            self.last_action = "approval_request_only"
            return "unclear"

        decision, reason = evaluate(self.profile, notice)
        existing = self.db.get_notice_by_source(source_key) or self.db.get_notice(message_id)
        sheet_row = existing["sheet_row"] if existing else None
        event_id = existing["calendar_event_id"] if existing else None

        if decision == NoticeDecision.UNCLEAR:
            notice_id = self.db.save_pending(message_id, notice.model_dump(mode="json"), reason)
            self.telegram.send_sync(mask_sensitive(f"Approval required for notice {notice_id}: {reason}. Reply Approve, Edit, or Reject."))
            self.db.upsert_notice(message_id, fingerprint, notice.title, notice.deadline.isoformat() if notice.deadline else None, "unclear", reason, source_key=source_key)
            self.db.mark_processed(message_id, "pending", notice.model_dump(mode="json"))
            self.audit.record("pending", message_id=message_id, reason=reason)
            self.last_action = "approval_request_only"
            return "unclear"

        sheet_row = self.sheets.upsert_row(notice, decision.value, reason, sheet_row)
        event_id = event_id
        changed = existing is not None and existing["fingerprint"] != fingerprint
        if decision == NoticeDecision.ELIGIBLE and (notice.event_time or notice.deadline):
            event_id = self.calendar.upsert_event(message_id, notice, event_id)
            if changed:
                self.telegram.send_sync(mask_sensitive(f"Updated deadline: {notice.title} - deadline {notice.deadline or 'not stated'}"))
                self.last_action = "sheet+calendar_updated+telegram"
            else:
                self.telegram.send_sync(mask_sensitive(f"Eligible: {notice.title} - deadline {notice.deadline or 'not stated'}"))
                self.last_action = "sheet+calendar+telegram"
        else:
            self.telegram.send_sync(mask_sensitive(f"Not eligible: {notice.title} - {reason}"))
            self.last_action = "sheet+telegram"

        deadline_text = notice.deadline.isoformat() if notice.deadline else None
        self.db.upsert_notice(message_id, fingerprint, notice.title, deadline_text, decision.value, reason, sheet_row, event_id, source_key)
        self.db.mark_processed(message_id, decision.value, notice.model_dump(mode="json"))
        self.audit.record("routed", message_id=message_id, decision=decision.value, reason=reason)
        return decision.value
