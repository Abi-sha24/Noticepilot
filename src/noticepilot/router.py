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

    def route(self, message_id: str, notice, prompt_injection: bool = False) -> str:
        if prompt_injection:
            notice_id = self.db.save_pending(message_id, notice.model_dump(mode="json"), "Prompt injection detected")
            self.telegram.send_sync(mask_sensitive(f"Approval required for notice {notice_id}: prompt injection or instruction-like content was detected. Reply Approve, Edit, or Reject."))
            self.db.mark_processed(message_id, "pending", notice.model_dump(mode="json"))
            self.audit.record("pending", message_id=message_id, reason="prompt_injection")
            return "unclear"

        decision, reason = evaluate(self.profile, notice)
        fingerprint = hashlib.sha256(notice.model_dump_json().encode()).hexdigest()
        existing = self.db.get_notice(message_id)
        sheet_row = existing["sheet_row"] if existing else None
        event_id = existing["calendar_event_id"] if existing else None

        if decision == NoticeDecision.UNCLEAR:
            notice_id = self.db.save_pending(message_id, notice.model_dump(mode="json"), reason)
            self.telegram.send_sync(mask_sensitive(f"Approval required for notice {notice_id}: {reason}. Reply Approve, Edit, or Reject."))
            self.db.upsert_notice(message_id, fingerprint, notice.title, str(notice.deadline) if notice.deadline else None, "unclear", reason)
            self.db.mark_processed(message_id, "pending", notice.model_dump(mode="json"))
            self.audit.record("pending", message_id=message_id, reason=reason)
            return "unclear"

        sheet_row = self.sheets.upsert_row(notice, decision.value, reason, sheet_row)
        event_id = event_id
        if decision == NoticeDecision.ELIGIBLE and (notice.event_time or notice.deadline):
            event_id = self.calendar.upsert_event(message_id, notice, event_id)
            self.telegram.send_sync(mask_sensitive(f"Eligible: {notice.title} - deadline {notice.deadline or 'not stated'}"))
        else:
            self.telegram.send_sync(mask_sensitive(f"Not eligible: {notice.title} - {reason}"))

        deadline_text = str(notice.deadline) if notice.deadline else None
        self.db.upsert_notice(message_id, fingerprint, notice.title, deadline_text, decision.value, reason, sheet_row, event_id)
        self.db.mark_processed(message_id, decision.value, notice.model_dump(mode="json"))
        self.audit.record("routed", message_id=message_id, decision=decision.value, reason=reason)
        return decision.value
