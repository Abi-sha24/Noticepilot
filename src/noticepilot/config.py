from __future__ import annotations

import os
from pathlib import Path

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field

load_dotenv()


class Settings(BaseModel):
    model_config = ConfigDict(extra="ignore")

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"
    gmail_label: str = "NoticePilot"
    google_credentials_file: str = "credentials.json"
    google_token_file: str = "token.json"
    google_sheet_id: str = ""
    google_calendar_id: str = "primary"
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    timezone: str = "Asia/Kolkata"
    db_path: str = "data/noticepilot.sqlite3"

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            gemini_api_key=os.getenv("GEMINI_API_KEY", ""),
            gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.0-flash"),
            gmail_label=os.getenv("GMAIL_LABEL", "NoticePilot"),
            google_credentials_file=os.getenv("GOOGLE_CREDENTIALS_FILE", "credentials.json"),
            google_token_file=os.getenv("GOOGLE_TOKEN_FILE", "token.json"),
            google_sheet_id=os.getenv("GOOGLE_SHEET_ID", ""),
            google_calendar_id=os.getenv("GOOGLE_CALENDAR_ID", "primary"),
            telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", ""),
            telegram_chat_id=os.getenv("TELEGRAM_CHAT_ID", ""),
            timezone=os.getenv("TIMEZONE", "Asia/Kolkata"),
            db_path=os.getenv("DB_PATH", "data/noticepilot.sqlite3"),
        )


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = "Student"
    branch: str = "CSE"
    degree: str = "B.Tech"
    graduation_year: int = 2027
    cgpa: float = 7.0
    tenth_percent: float | None = None
    twelfth_percent: float | None = None
    backlogs: int = 0
    skills: list[str] = Field(default_factory=list)
    blocked_companies: list[str] = Field(default_factory=list)
    phone: str = ""
    student_id: str = ""


def load_profile(path: str | Path = "profile.yaml") -> Profile:
    profile_path = Path(path)
    if not profile_path.exists():
        return Profile()
    with profile_path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    return Profile.model_validate(data)
