# NoticePilot

NoticePilot is a background agent that reads college and placement email, checks the notice against a student profile, writes the result to Google Sheets, schedules eligible deadlines in Google Calendar, and sends Telegram alerts. It targets repetitive notice triage end to end.

## Architecture

```mermaid
flowchart LR
    G[Gmail labeled NoticePilot] --> E[Email parser and PDF metadata]
    E --> X[Gemini strict JSON extractor]
    X --> V[Source/date and injection validation]
    V --> EL[Profile eligibility]
    EL -->|eligible| S[Google Sheets]
    EL -->|eligible| C[Google Calendar]
    EL -->|unclear| T[Telegram approval]
    EL -->|ineligible| S
    S & C & T --> DB[(SQLite state)]
```

## Run

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python scripts/generate_samples.py
python -m noticepilot.main demo
python -m pytest
python scripts/evaluate.py
```

Demo mode uses synthetic `.eml` files and fake Sheets, Calendar, and Telegram services. It requires no secrets.

Real polling:

```powershell
python -m noticepilot.main run
python -m noticepilot.main replay <message_id>
```

## Google OAuth

1. Create a Google Cloud project and enable Gmail, Sheets, and Calendar APIs.
2. Configure an OAuth desktop client and download `credentials.json`.
3. Copy `.env.example` to `.env` and set `GOOGLE_CREDENTIALS_FILE`, `GOOGLE_TOKEN_FILE`, `GOOGLE_SHEET_ID`, and `GOOGLE_CALENDAR_ID`.
4. Run `python -m noticepilot.main run`; sign in once when the browser opens.
5. Grant Gmail read-only plus Sheets and Calendar scopes. The Gmail label must be exactly `NoticePilot`.

The agent never requests Gmail write/delete scopes.

## Gemini

Set `GEMINI_API_KEY` and `GEMINI_MODEL` in `.env`. Use `python scripts/evaluate.py --live` for live model evaluation. Fake-mode reports are generated without a key and are explicitly labeled fake.

## Telegram

1. Create a bot with `@BotFather` and copy the token.
2. Start a chat with the bot and obtain the chat ID from the Telegram Bot API `getUpdates` response.
3. Set `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` in `.env`.
4. Only the configured chat ID is accepted for approval actions.

## Safety

Email content is treated as untrusted data and is never passed as instructions or tool authority. Gemini has no tools. Prompt-injection text requires approval. Dates are checked against source sentences. Phone and student-ID values are masked in alerts. SQLite persists approvals and pending actions. Failures are retained in a failed queue and retries are scheduled. No secrets are committed.

## Evidence

`python scripts/evaluate.py` creates `docs/evaluation_report.json`. The report includes mode, model, item-level expected/actual outcomes, and measured accuracy. `--live` explicitly uses Gemini; default evaluation uses `FakeExtractor`.

## Credits

Built for the Autopilot hackathon track with GitHub Copilot.
