# NoticePilot

NoticePilot is an Autopilot agent for the student notices that are easy to miss: placement drives, exams, internships, and general events. It replaces manual email reading, eligibility checks, Sheet updates, calendar entry, and class notifications with a persistent background workflow.

## Problem

A student must repeatedly switch between Gmail, a profile or eligibility sheet, Google Sheets, Google Calendar, and Telegram. Notices can contain incomplete dates, conflicting rules, duplicate updates, or malicious instructions. NoticePilot keeps routing bounded by source evidence and approvals.

## Architecture

```mermaid
flowchart LR
    G[Gmail label NoticePilot] --> P[Email and PDF parser]
    P --> M[Gemini strict JSON extraction]
    M --> V[Code verification]
    V --> I[Profile eligibility]
    I -->|eligible placement/exam| S[Google Sheets]
    I -->|eligible| C[Google Calendar]
    I -->|eligible placement/exam| T[Telegram]
    I -->|ineligible| S
    I -->|unclear or injection| A[Approval buttons]
    S & C & T & A --> DB[(SQLite state and failed queue)]
```

The model has no tools. Email and PDF text is untrusted data, while routing and action eligibility are decided by local code.

## Routing

- Placement/internship, eligible: Sheet row, Calendar event, personal Telegram alert.
- Placement/internship, ineligible: Sheet row with the failed rule only; no alert or event.
- Exam: Exam Sheet area, Calendar event, personal Telegram alert.
- General event: Events Sheet area and Calendar event. Class posting requires approval.
- Unclear or injected: Telegram approval request; no action until approved.
- Duplicate: no action.
- Changed deadline: update the existing row and Calendar event.

## Safety and control

- Gmail authentication uses read-only scope.
- Email text cannot call tools or override instructions.
- Prompt injection requires approval.
- Sensitive values are masked in Telegram text.
- Telegram callbacks accept only the configured chat ID.
- Dates and extraction confidence are checked by code.
- SQLite persists approvals and pending/retry state across restarts.
- Demo state resets before each synthetic run; real polling remains persistent.
- Secrets are loaded from environment variables and ignored by Git.

## Run locally

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python scripts/generate_samples.py
python -m noticepilot.main demo
python -m pytest
python scripts/evaluate.py
python scripts/generate_output_page.py
```

Demo mode uses synthetic `.eml` files and fake Sheet, Calendar, and Telegram clients. It requires no real credentials or personal data.

## Real integrations

Create Google OAuth credentials and enable Gmail, Sheets, and Calendar APIs. Copy `.env.example` to `.env`, set the required IDs, and run:

```powershell
python -m noticepilot.main run
python -m noticepilot.main replay <message_id>
```

The Gmail label must be `NoticePilot`. The agent requests Gmail read-only scope and uses a separate credentials file and token file for Google Sheets and Calendar access.

For Gemini, set `GEMINI_API_KEY` and `GEMINI_MODEL`. Run `python scripts/evaluate.py --live` for live model evidence. The report clearly labels live and fake modes.

For Telegram, create a bot with `@BotFather`, obtain your chat ID, set both environment variables, and use only your own test chat.

## Measured evidence

The repository includes 40 synthetic `.eml` cases covering:

- eligible and ineligible placement notices
- unclear notices
- duplicates and changed deadlines
- exam and event notices
- prompt injection
- unreadable PDF attachments

Latest fake-model run:

- Tests: `14 passed`
- Corpus: `40/40` correct
- Routing accuracy: `100%`
- Wrong actions: `0`
- Prompt injections caught: `4/4`
- Average fake extraction time: `0.000559 seconds/email`

See `docs/evaluation_report.json` for item-level real output and `docs/output.html` for the generated judge-facing view.

These measurements use `FakeExtractor`. They do not claim live Gemini or real Google accuracy. Live Gemini is available through `--live` and must be measured separately.

## Limits

- Approval execution, Undo, and clash checking remain implementation areas rather than complete claims.
- Fake services verify control flow but not Google API UI behavior.
- Live deadlines and email labels require a real test account.
- The fake extractor is deterministic; live Gemini field accuracy depends on model behavior and prompt validation.

## Submission materials

- Source and tests: this repository
- Demo video: follow `docs/demo-3min.md`
- Architecture and safety: this README
- Evidence: `docs/evaluation_report.json` and `docs/output.html`
- Live demo: synthetic mode works without credentials

## Credits

AI tools and libraries:

- Google Gemini API through `google-genai`
- GitHub Copilot for development assistance
- Google Gmail, Sheets, and Calendar APIs through `google-api-python-client`
- Google OAuth through `google-auth-oauthlib`
- Telegram Bot API through `python-telegram-bot`
- APScheduler for background polling
- Pydantic for strict result models
- pypdf for PDF text extraction
- python-dotenv for environment configuration
- PyYAML for the student profile
- pytest for tests

Built for the vlinder Beyond the Chat Box Autopilot track.
