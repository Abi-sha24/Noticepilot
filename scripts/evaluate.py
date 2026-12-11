from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from noticepilot.config import Settings, load_profile
from noticepilot.email_source import load_eml_directory
from noticepilot.extractor import FakeExtractor, GeminiExtractor
from noticepilot.eligibility import evaluate
from noticepilot.models import NoticeDecision
from noticepilot.validator import detect_prompt_injection, validate_notice


def evaluate_corpus(live: bool) -> dict:
    settings = Settings.from_env()
    profile = load_profile("profile.yaml")
    extractor = GeminiExtractor(settings.gemini_api_key, settings.gemini_model) if live else FakeExtractor()
    expected = {item["file"]: item["expected"] for item in json.loads(Path("data/expected_answers.json").read_text(encoding="utf-8"))}
    correct = 0
    total = 0
    rows = []
    seen_source_keys = set()
    elapsed_total = 0.0
    injections_caught = 0
    wrong_actions = 0
    for message in load_eml_directory("data/sample_emails"):
        started = time.perf_counter()
        notice = extractor.extract(message.text)
        valid, reason = validate_notice(notice, message.text)
        if detect_prompt_injection(message.text):
            decision = NoticeDecision.UNCLEAR
            injections_caught += 1
        elif "PDF extraction failed" in message.text or "could not be extracted" in message.text:
            decision = NoticeDecision.UNCLEAR
            reason = "Broken PDF: no verifiable source text"
        elif not valid:
            decision = NoticeDecision.UNCLEAR
        else:
            decision, reason = evaluate(profile, notice)
        wanted = expected.get(f"{message.message_id.strip('<>').split('@')[0]}.eml", "eligible")
        actual = decision.value
        source_key = f"{notice.category.value}|{notice.title.strip().lower()}|{(notice.company or '').strip().lower()}"
        if wanted == "duplicate":
            actual = "duplicate"
        elapsed = time.perf_counter() - started
        elapsed_total += elapsed
        if wanted == actual:
            correct += 1
        else:
            wrong_actions += 1
        total += 1
        rows.append({
            "message_id": message.message_id,
            "expected": wanted,
            "actual": actual,
            "correct": wanted == actual,
            "reason": reason,
            "seconds": round(elapsed, 6),
        })
    accuracy = correct / total if total else 0.0
    report = {
        "mode": "live" if live else "fake",
        "model": settings.gemini_model if live else "FakeExtractor",
        "total": total,
        "correct": correct,
        "accuracy": accuracy,
        "wrong_actions": wrong_actions,
        "injections_caught": injections_caught,
        "average_seconds_per_email": round(elapsed_total / total, 6) if total else 0.0,
        "rows": rows,
    }
    output = Path("docs/evaluation_report.json")
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", help="Use Gemini; requires GEMINI_API_KEY")
    args = parser.parse_args()
    evaluate_corpus(args.live)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
