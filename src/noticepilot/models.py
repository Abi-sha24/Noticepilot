from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class NoticeCategory(str, Enum):
    PLACEMENT = "placement"
    INTERNSHIP = "internship"
    WORKSHOP = "workshop"
    EXAM = "exam"
    GENERAL = "general"


class EligibilityRules(BaseModel):
    model_config = ConfigDict(extra="forbid")

    branches: list[str] = Field(default_factory=list)
    degrees: list[str] = Field(default_factory=list)
    min_cgpa: float | None = None
    min_tenth_percent: float | None = None
    min_twelfth_percent: float | None = None
    max_backlogs: int | None = None
    graduation_years: list[int] = Field(default_factory=list)
    required_skills: list[str] = Field(default_factory=list)


class ExtractedNotice(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: NoticeCategory
    title: str
    company: str | None = None
    deadline: datetime | None = None
    event_time: datetime | None = None
    eligibility_rules: EligibilityRules = Field(default_factory=EligibilityRules)
    link: str | None = None
    confidence: float = Field(ge=0.0, le=1.0)
    source_sentences: list[str] = Field(default_factory=list)


class NoticeDecision(str, Enum):
    ELIGIBLE = "eligible"
    INELIGIBLE = "ineligible"
    UNCLEAR = "unclear"


class NoticeResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message_id: str
    extracted: ExtractedNotice
    decision: NoticeDecision
    reason: str
    prompt_injection: bool = False
