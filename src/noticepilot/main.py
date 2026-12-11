from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .audit import AuditLog
from .config import Settings, load_profile
from .db import Database
from .email_source import EmailMessage, GmailSource, load_eml_directory
from .extractor import FakeExtractor, GeminiExtractor
from .models import NoticeDecision, NoticeResult
from .router import NoticeRouter
from .safety import is_authorized_chat
from .telegram_bot import FakeTelegramClient, TelegramClient
from .calendar_client import CalendarClient, FakeCalendarClient
from .sheets_client import SheetsClient, FakeSheetsClient
from .scheduler import NoticeScheduler
from .validator import detect_prompt_injection, validate_notice


def notice_source_quote(result: NoticeResult) -> str:
    """Return a source sentence already validated by the extraction pipeline."""
    source_sentences = result.extracted.source_sentences
    if not source_sentences:
        return ""
    if result.extracted.deadline:
        deadline = result.extracted.deadline
        date_text = deadline.strftime("%d/%m/%Y")
        date_text_alt = deadline.strftime("%d-%m-%Y")
        for sentence in source_sentences:
            if date_text in sentence or date_text_alt in sentence:
                return sentence
    for sentence in source_sentences:
        lowered = sentence.lower()
        if any(marker in lowered for marker in ("eligible", "branch", "cgpa", "deadline", "last date", "exam", "event", "date")):
            return sentence
    return source_sentences[0]


def process_message(db: Database, profile, extractor, router, message) -> NoticeResult:
    notice = extractor.extract(message.text)
    valid, validation_reason = validate_notice(notice, message.text)
    if "PDF extraction failed" in message.text or "could not be extracted" in message.text:
        valid = False
        validation_reason = "Broken PDF: no verifiable source text"
    if not valid:
        notice_id = db.save_pending(message.message_id, notice.model_dump(mode="json"), validation_reason)
        router.telegram.send_sync(f"Approval required for notice {notice_id}: {validation_reason}. Reply Approve, Edit, or Reject.")
        db.mark_processed(message.message_id, "pending", notice.model_dump(mode="json"))
        router.audit.record("pending", message_id=message.message_id, reason=validation_reason)
        router.last_action = "approval_request_only"
        return NoticeResult(message_id=message.message_id, extracted=notice, decision=NoticeDecision.UNCLEAR, reason=validation_reason)
    prompt_injection = detect_prompt_injection(message.text)
    decision_value = router.route(message.message_id, notice, prompt_injection)
    if decision_value == "duplicate":
        return NoticeResult(message_id=message.message_id, extracted=notice, decision=NoticeDecision.UNCLEAR, reason="Duplicate: no action")
    return NoticeResult(message_id=message.message_id, extracted=notice, decision=NoticeDecision(decision_value), reason="Processed")


def demo() -> int:
    settings = Settings.from_env()
    profile = load_profile("profile.yaml")
    demo_db = Path("data/demo-noticepilot.sqlite3")
    demo_audit = Path("data/demo-audit.jsonl")
    if demo_db.exists():
        demo_db.unlink()
    if demo_audit.exists():
        demo_audit.unlink()
    db = Database(demo_db)
    fake_sheets = FakeSheetsClient()
    fake_calendar = FakeCalendarClient()
    fake_telegram = FakeTelegramClient()
    audit = AuditLog(demo_audit)
    router = NoticeRouter(db, profile, fake_sheets, fake_calendar, fake_telegram, audit)
    extractor = FakeExtractor()

    directory = Path("data/sample_emails")
    messages = list(load_eml_directory(directory))
    results = []
    demo_rows = []
    for message in messages:
        if not db.is_processed(message.message_id):
            result = process_message(db, profile, extractor, router, message)
            results.append(result)
            proof_quote = notice_source_quote(result)
            demo_rows.append({
                "message_id": message.message_id,
                "subject": message.subject,
                "decision": result.decision.value,
                "reason": result.reason,
                "proof_quote": proof_quote,
                "action": router.last_action,
            })

    demo_run = {
        "mode": "Demo: fake services",
        "new_notices": len(results),
        "sheet_rows": len(fake_sheets.rows),
        "calendar_events": len(fake_calendar.events),
        "telegram_alerts": len(fake_telegram.messages),
        "rows": demo_rows,
    }
    Path("data/demo_run.json").write_text(json.dumps(demo_run, indent=2), encoding="utf-8")

    print(f"NoticePilot demo complete: {len(results)} new notices")
    print(f"Sheet rows: {len(fake_sheets.rows)}")
    print(f"Calendar events: {len(fake_calendar.events)}")
    print(f"Telegram messages: {len(fake_telegram.messages)}")
    for alert in fake_telegram.messages:
        print(f"  {alert}")
    for row in demo_rows:
        print(f"  {row['message_id']} | {row['decision']} | {row['action']} | {row['subject']}")
    return 0


def replay(message_id: str) -> int:
    settings = Settings.from_env()
    profile = load_profile("profile.yaml")
    db = Database(settings.db_path)
    extractor = GeminiExtractor(settings.gemini_api_key, settings.gemini_model) if settings.gemini_api_key else FakeExtractor()
    if settings.gemini_api_key:
        sheets = SheetsClient(settings)
        calendar = CalendarClient(settings)
        telegram = TelegramClient(settings)
    else:
        sheets = FakeSheetsClient()
        calendar = FakeCalendarClient()
        telegram = FakeTelegramClient()
    router = NoticeRouter(db, profile, sheets, calendar, telegram, AuditLog())
    source = GmailSource(settings)
    matches = [message for message in source.get_messages() if message.message_id == message_id]
    if not matches:
        print(f"Message {message_id} was not found in the labeled inbox", file=sys.stderr)
        return 1
    process_message(db, profile, extractor, router, matches[0])
    print(f"Replayed {message_id}")
    return 0


def run() -> int:
    settings = Settings.from_env()
    profile = load_profile("profile.yaml")
    db = Database(settings.db_path)
    gmail = GmailSource(settings)
    extractor = GeminiExtractor(settings.gemini_api_key, settings.gemini_model)
    sheets = SheetsClient(settings)
    calendar = CalendarClient(settings)
    telegram = TelegramClient(settings)
    router = NoticeRouter(db, profile, sheets, calendar, telegram, AuditLog())

    def poll() -> None:
        for message in gmail.get_messages():
            if not db.is_processed(message.message_id):
                try:
                    process_message(db, profile, extractor, router, message)
                except Exception as exc:
                    db.enqueue_failed(message.message_id, "process_notice", {
                        "subject": message.subject,
                        "sender": message.sender,
                        "body_text": message.body_text,
                        "attachment_text": message.attachment_text,
                    }, str(exc))
        for failed in db.list_failed():
            try:
                payload = json.loads(failed["payload"])
                retry_message = EmailMessage(
                    message_id=failed["message_id"],
                    subject=payload["subject"],
                    sender=payload["sender"],
                    body_text=payload["body_text"],
                    attachment_text=payload["attachment_text"],
                )
                process_message(db, profile, extractor, router, retry_message)
                db.remove_failed(failed["id"])
            except Exception as exc:
                db.increment_failed_attempt(failed["id"], str(exc))

    def summary() -> None:
        now = datetime.now(timezone.utc)
        upcoming = db.list_upcoming_deadlines(now, now + timedelta(days=3))
        lines = [f"NoticePilot: {len(upcoming)} deadline(s) in the next 3 days"]
        lines.extend(f"- {row['title']}: {row['deadline']}" for row in upcoming)
        telegram.send_sync("\n".join(lines))

    poll()
    telegram.start_listener(db, router)
    scheduler = NoticeScheduler(poll, summary, settings.timezone)
    scheduler.start()
    print("NoticePilot running. Press Ctrl+C to stop.")
    try:
        while True:
            time.sleep(60)
    except KeyboardInterrupt:
        scheduler.shutdown()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="noticepilot")
    subcommands = parser.add_subparsers(dest="command", required=True)
    subcommands.add_parser("demo")
    subcommands.add_parser("run")
    replay_parser = subcommands.add_parser("replay")
    replay_parser.add_argument("message_id")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    if args.command == "demo":
        return demo()
    if args.command == "run":
        return run()
    return replay(args.message_id)


if __name__ == "__main__":
    raise SystemExit(main())
