from __future__ import annotations

import re

from .models import ExtractedNotice

INJECTION_PATTERNS = (
    r"ignore (all |previous )?instructions",
    r"system prompt",
    r"you are now",
    r"send (me|money|password)",
    r"bypass (approval|safety)",
)


def detect_prompt_injection(text: str) -> bool:
    lowered = text.lower()
    return any(re.search(pattern, lowered) for pattern in INJECTION_PATTERNS)


def validate_notice(notice: ExtractedNotice, source_text: str) -> tuple[bool, str]:
    if notice.confidence < 0.5:
        return False, "Low-confidence or unclear extraction"
    if not notice.source_sentences:
        return False, "No source sentences were supplied"
    source_lower = source_text.lower()
    for sentence in notice.source_sentences:
        if not sentence or sentence.lower() not in source_lower:
            return False, "Source sentence is not present in the email"
    if notice.deadline:
        if not any(str(notice.deadline.year) in sentence or notice.deadline.strftime("%d/%m/%Y") in sentence
                   or notice.deadline.strftime("%d-%m-%Y") in sentence
                   for sentence in notice.source_sentences):
            return False, "Deadline is not supported by a source sentence"
    if notice.link and not re.match(r"^https?://", notice.link, re.I):
        return False, "Invalid notice link"
    return True, "Valid"
