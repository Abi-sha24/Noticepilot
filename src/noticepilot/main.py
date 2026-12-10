from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from .audit import AuditLog
from .config import Settings, load_profile
from .db import Database
from .email_source import GmailSource, load_eml_directory
from .extractor import FakeExtractor, GeminiExtractor
from .models import NoticeResult
from .router import NoticeRouter
from .safety import is_authorized_chat
from .telegram_bot import FakeTelegramClient, TelegramClient
from .calendar_client import CalendarClient, FakeCalendarClient
from .sheets_client import SheetsClient, FakeSheetsClient
from .scheduler import NoticeScheduler
from .validator import detect_prompt_injection, validate_notice


def process_message(db: Database, profile, extractor, router, message) -> NoticeResult:
    notice = extractor.extract(message.text)
    valid, validation_reason = validate_notice(notice, message.text)
    if not valid:
        from .models import NoticeDecision
        notice_id = db.save_pending(message.message_id, notice.model_dump(mode="json"), validation_reason)
        router.telegram.send_sync(f"Approval required for notice {notice_id}: {validation_reason}. Reply Approve, Edit, or Reject.")
        db.mark_processed(message.message_id, "pending", notice.model_dump(mode="json"))
        router.audit.record("pending", message_id=message.message_id, reason=validation_reason)
        return NoticeResult(message_id=message.message_id, extracted=notice, decision=NoticeDecision.UNCLEAR, reason=validation_reason)
    prompt_injection = detect_prompt_injection(message.text)
    decision_value = router.route(message.message_id, notice, prompt_injection)
    from .models import NoticeDecision
    return NoticeResult(message_id=message.message_id, extracted=notice, decision=NoticeDecision(decision_value), reason="Processed")


def demo() -> int:
    settings = Settings.from_env()
    profile = load_profile("profile.yaml")
    db = Database("data/demo-noticepilot.sqlite3")
    fake_sheets = FakeSheetsClient()
    fake_calendar = FakeCalendarClient()
    fake_telegram = FakeTelegramClient()
    audit = AuditLog("data/demo-audit.jsonl")
    router = NoticeRouter(db, profile, fake_sheets, fake_calendar, fake_telegram, audit)
    extractor = FakeExtractor()

    directory = Path("data/sample_emails")
    messages = list(load_eml_directory(directory))
    results = []
    for message in messages:
        if not db.is_processed(message.message_id):
            results.append(process_message(db, profile, extractor, router, message))

    print(f"NoticePilot demo complete: {len(results)} new notices")
    print(f"Sheet rows: {len(fake_sheets.rows)}")
    print(f"Calendar events: {len(fake_calendar.events)}")
    print(f"Telegram messages: {len(fake_telegram.messages)}")
    for alert in fake_telegram.messages:
        print(f"  {alert}")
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
                process_message(db, profile, extractor, router, message)

    def summary() -> None:
        # A concise summary of notices stored by the last poll.
        telegram.send_sync("NoticePilot daily summary: check the Sheet for deadlines in the next 3 days.")

    poll()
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
