# NoticePilot 3-Minute Demo

1. **0:00-0:20** - Open the project and state the real chore: students miss placement notices and deadlines.
2. **0:20-0:45** - Run `python -m noticepilot.main demo`. Show 30 synthetic emails, fake Sheet, fake Calendar, and Telegram alerts.
3. **0:45-1:15** - Explain the pipeline: Gmail label, strict JSON extraction, source validation, profile eligibility, idempotent routing.
4. **1:15-1:45** - Point out a duplicate and changed-deadline case. Open SQLite and show one stored row with the latest deadline.
5. **1:45-2:15** - Show an ineligible branch, a vague date, and prompt-injection approval case.
6. **2:15-2:40** - Show [docs/evaluation_report.json](evaluation_report.json) and state that it is fake/live labeled, never invented.
7. **2:40-3:00** - Explain safety: Gmail read-only, authorized Telegram chat, masked sensitive values, retry queue, and restart-persistent approvals.
