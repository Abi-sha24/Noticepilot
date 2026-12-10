from __future__ import annotations


class FakeCalendarClient:
    def __init__(self):
        self.events: dict[str, dict] = {}

    def upsert_event(self, key: str, notice, existing_event_id: str | None = None) -> str:
        event_id = existing_event_id or f"event-{len(self.events) + 1}"
        self.events[event_id] = {
            "summary": notice.title,
            "start": str(notice.event_time or notice.deadline),
            "reminders": {"useDefault": False, "overrides": [{"method": "popup", "minutes": 60}]},
        }
        return event_id


class CalendarClient:
    def __init__(self, settings):
        self.settings = settings

    def authenticate(self):
        import os
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build

        scopes = ["https://www.googleapis.com/auth/calendar"]
        credentials = None
        token_path = os.path.abspath(self.settings.google_token_file)
        if os.path.exists(token_path):
            credentials = Credentials.from_authorized_user_file(token_path, scopes)
        if not credentials or not credentials.valid:
            if credentials and credentials.expired and credentials.refresh_token:
                credentials.refresh(Request())
            else:
                flow = InstalledAppFlow.from_client_secrets_file(self.settings.google_credentials_file, scopes)
                credentials = flow.run_local_server(port=0)
            with open(token_path, "w", encoding="utf-8") as handle:
                handle.write(credentials.to_json())
        return build("calendar", "v3", credentials=credentials)

    def upsert_event(self, key: str, notice, existing_event_id: str | None = None) -> str:
        service = self.authenticate()
        start = notice.event_time or notice.deadline
        if start is None:
            raise ValueError("No event time available")
        body = {
            "summary": notice.title,
            "description": f"Company: {notice.company or ''}\nKey: {key}",
            "start": {"dateTime": start.isoformat(), "timeZone": self.settings.timezone},
            "end": {"dateTime": start.replace(hour=start.hour + 1 if start.hour < 23 else 23).isoformat(), "timeZone": self.settings.timezone},
            "reminders": {"useDefault": False, "overrides": [{"method": "popup", "minutes": 60}, {"method": "popup", "minutes": 1440}]},
        }
        if existing_event_id:
            service.events().update(calendarId=self.settings.google_calendar_id, eventId=existing_event_id, body=body).execute()
            return existing_event_id
        created = service.events().insert(calendarId=self.settings.google_calendar_id, body=body).execute()
        return created["id"]
