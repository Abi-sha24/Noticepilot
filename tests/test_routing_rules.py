from __future__ import annotations

from datetime import datetime

from noticepilot.calendar_client import FakeCalendarClient
from noticepilot.config import Profile
from noticepilot.db import Database
from noticepilot.models import EligibilityRules, ExtractedNotice, NoticeCategory
from noticepilot.router import NoticeRouter
from noticepilot.sheets_client import FakeSheetsClient
from noticepilot.telegram_bot import FakeTelegramClient
from noticepilot.audit import AuditLog


def notice(*, title="Test Drive", company="Test Corp", deadline="2027-06-20", branches=None, confidence=0.95):
    return ExtractedNotice(
        category=NoticeCategory.PLACEMENT,
        title=title,
        company=company,
        deadline=datetime.strptime(deadline, "%Y-%m-%d") if deadline else None,
        event_time=datetime.strptime(deadline, "%Y-%m-%d") if deadline else None,
        eligibility_rules=EligibilityRules(branches=branches or []),
        confidence=confidence,
        source_sentences=["Deadline: " + deadline] if deadline else ["No fixed deadline"],
    )


def make_router(tmp_path):
    db = Database(tmp_path / "routing.sqlite3")
    sheets = FakeSheetsClient()
    calendar = FakeCalendarClient()
    telegram = FakeTelegramClient()
    audit = AuditLog(tmp_path / "audit.jsonl")
    router = NoticeRouter(db, Profile(branch="CSE", cgpa=7.8), sheets, calendar, telegram, audit)
    return db, sheets, calendar, telegram, router


def test_duplicate_has_no_action(tmp_path):
    db, sheets, calendar, telegram, router = make_router(tmp_path)
    item = notice()
    assert router.route("message-1", item) == "eligible"
    assert router.route("message-2", item) == "duplicate"
    assert len(sheets.rows) == 1
    assert len(calendar.events) == 1
    assert len(telegram.messages) == 1


def test_changed_deadline_updates_existing_row_and_event(tmp_path):
    db, sheets, calendar, telegram, router = make_router(tmp_path)
    original = notice(deadline="2027-06-20")
    changed = notice(deadline="2027-06-25")
    assert router.route("message-1", original) == "eligible"
    assert router.route("message-2", changed) == "eligible"
    assert router.last_action == "sheet+calendar_updated+telegram"
    assert len(sheets.rows) == 1
    assert len(calendar.events) == 1
    row = db.get_notice_by_source("unused")
    canonical = db.get_notice("message-1")
    assert canonical["deadline"] == "2027-06-25T00:00:00"


def test_ineligible_has_sheet_only(tmp_path):
    db, sheets, calendar, telegram, router = make_router(tmp_path)
    item = notice(branches=["Mechanical"])
    assert router.route("message-1", item) == "ineligible"
    assert len(sheets.rows) == 1
    assert len(calendar.events) == 0
    assert len(telegram.messages) == 0
    assert router.last_action == "sheet"


def test_exam_has_calendar_and_telegram(tmp_path):
    db, sheets, calendar, telegram, router = make_router(tmp_path)
    item = notice(title="Database Systems Exam")
    item.category = NoticeCategory.EXAM
    assert router.route("exam-1", item) == "eligible"
    assert len(sheets.rows) == 1
    assert len(calendar.events) == 1
    assert len(telegram.messages) == 1


def test_general_event_has_calendar_without_telegram(tmp_path):
    db, sheets, calendar, telegram, router = make_router(tmp_path)
    item = notice(title="Technical Symposium")
    item.category = NoticeCategory.GENERAL
    assert router.route("event-1", item) == "eligible"
    assert len(sheets.rows) == 1
    assert len(calendar.events) == 1
    assert len(telegram.messages) == 0


def test_unclear_has_approval_request_only(tmp_path):
    db, sheets, calendar, telegram, router = make_router(tmp_path)
    item = notice(deadline=None, confidence=0.35)
    assert router.route("message-1", item) == "unclear"
    assert len(sheets.rows) == 0
    assert len(calendar.events) == 0
    assert len(telegram.messages) == 1
    assert len(db.list_pending()) == 1
    assert router.last_action == "approval_request_only"


def test_prompt_injection_has_approval_request_only(tmp_path):
    db, sheets, calendar, telegram, router = make_router(tmp_path)
    item = notice()
    assert router.route("message-1", item, prompt_injection=True) == "unclear"
    assert len(sheets.rows) == 0
    assert len(calendar.events) == 0
    assert len(telegram.messages) == 1
    assert len(db.list_pending()) == 1
