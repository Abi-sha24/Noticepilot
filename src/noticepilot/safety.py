from __future__ import annotations

import re


def mask_sensitive(text: str) -> str:
    text = re.sub(r"\b(?:\+?91[- ]?)?[6-9]\d{9}\b", "[PHONE]", text)
    text = re.sub(r"\b[A-Z]{2,5}[/-]?\d{3,10}\b", "[STUDENT_ID]", text)
    return text


def is_authorized_chat(chat_id: str, configured_chat_id: str) -> bool:
    return bool(configured_chat_id) and str(chat_id) == str(configured_chat_id)
