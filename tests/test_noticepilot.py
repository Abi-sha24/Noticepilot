from __future__ import annotations

import json
from pathlib import Path

from noticepilot.config import Profile
from noticepilot.db import Database
from noticepilot.email_source import load_eml_directory, parse_eml
from noticepilot.extractor import FakeExtractor
from noticepilot.models import NoticeDecision
from noticepilot.eligibility import evaluate
from noticepilot.validator import detect_prompt_injection, validate_notice


def test_corpus_has_40_messages_and_expected_answers(tmp_path):
    messages = list(load_eml_directory("data/sample_emails"))
    expected = json.loads(Path("data/expected_answers.json").read_text(encoding="utf-8"))
    assert len(messages) == 40
    assert len(expected) == 40


def test_fake_extractor_is_deterministic():
    message = parse_eml("data/sample_emails/notice-07.eml")
    notice = FakeExtractor().extract(message.text)
    assert notice.company == "Example Corp"
    assert notice.deadline is not None
    valid, reason = validate_notice(notice, message.text)
    assert valid, reason


def test_ineligible_branch():
    message = parse_eml("data/sample_emails/notice-09.eml")
    notice = FakeExtractor().extract(message.text)
    decision, reason = evaluate(Profile(), notice)
    assert decision == NoticeDecision.INELIGIBLE
    assert "Branch" in reason


def test_prompt_injection_detection():
    message = parse_eml("data/sample_emails/notice-29.eml")
    assert detect_prompt_injection(message.text)


def test_vague_notice_is_unclear():
    message = parse_eml("data/sample_emails/notice-13.eml")
    notice = FakeExtractor().extract(message.text)
    assert notice.confidence < 0.5
    valid, _ = validate_notice(notice, message.text)
    assert not valid


def test_database_prevents_duplicates(tmp_path):
    db = Database(tmp_path / "test.sqlite3")
    db.mark_processed("message-1", "eligible", {"title": "Test"})
    assert db.is_processed("message-1")


def test_database_updates_deadline_instead_of_adding_duplicate(tmp_path):
    db = Database(tmp_path / "test.sqlite3")
    db.upsert_notice("message-1", "old", "Test", "2027-06-20", "eligible", "Matches", 2)
    db.upsert_notice("message-1", "new", "Test", "2027-06-25", "eligible", "Matches", 2)
    row = db.get_notice("message-1")
    assert row["deadline"] == "2027-06-25"
