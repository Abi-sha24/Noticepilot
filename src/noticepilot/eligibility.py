from __future__ import annotations

from .config import Profile
from .models import ExtractedNotice, NoticeDecision


def evaluate(profile: Profile, notice: ExtractedNotice) -> tuple[NoticeDecision, str]:
    rules = notice.eligibility_rules
    if profile.branch in ["", "N/A"]:
        return NoticeDecision.UNCLEAR, "Student branch is missing"
    if notice.company and notice.company.lower() in {name.lower() for name in profile.blocked_companies}:
        return NoticeDecision.INELIGIBLE, f"Company {notice.company} is blocked"
    if rules.branches and profile.branch.lower() not in {branch.strip().lower() for branch in rules.branches}:
        return NoticeDecision.INELIGIBLE, f"Branch {profile.branch} not in eligible branches"
    if rules.degrees and profile.degree.lower() not in {degree.strip().lower() for degree in rules.degrees}:
        return NoticeDecision.INELIGIBLE, f"Degree {profile.degree} not eligible"
    if rules.graduation_years and profile.graduation_year not in rules.graduation_years:
        return NoticeDecision.INELIGIBLE, f"Graduation year {profile.graduation_year} not eligible"
    if rules.min_cgpa is not None and profile.cgpa < rules.min_cgpa:
        return NoticeDecision.INELIGIBLE, f"CGPA {profile.cgpa} below {rules.min_cgpa}"
    if rules.min_tenth_percent is not None and profile.tenth_percent is not None and profile.tenth_percent < rules.min_tenth_percent:
        return NoticeDecision.INELIGIBLE, f"X percentage below {rules.min_tenth_percent}"
    if rules.min_twelfth_percent is not None and profile.twelfth_percent is not None and profile.twelfth_percent < rules.min_twelfth_percent:
        return NoticeDecision.INELIGIBLE, f"XII percentage below {rules.min_twelfth_percent}"
    if rules.max_backlogs is not None and profile.backlogs > rules.max_backlogs:
        return NoticeDecision.INELIGIBLE, f"Backlogs {profile.backlogs} exceed {rules.max_backlogs}"
    profile_skills = {skill.lower() for skill in profile.skills}
    missing = [skill for skill in rules.required_skills if skill.lower() not in profile_skills]
    if missing:
        return NoticeDecision.INELIGIBLE, "Missing required skills: " + ", ".join(missing)
    if notice.confidence < 0.5:
        return NoticeDecision.UNCLEAR, "Low-confidence extraction"
    return NoticeDecision.ELIGIBLE, "Matches student profile"
