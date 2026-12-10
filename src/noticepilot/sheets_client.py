from __future__ import annotations


class FakeSheetsClient:
    def __init__(self):
        self.rows: list[list] = []

    def upsert_row(self, notice, status: str, reason: str, existing_row: int | None = None) -> int:
        row = [notice.title, notice.company or "", str(notice.deadline or ""), status, reason]
        if existing_row is not None:
            while len(self.rows) < existing_row:
                self.rows.append([])
            self.rows[existing_row - 1] = row
            return existing_row
        self.rows.append(row)
        return len(self.rows)


class SheetsClient:
    def __init__(self, settings):
        self.settings = settings

    def authenticate(self):
        import os
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build

        scopes = ["https://www.googleapis.com/auth/spreadsheets"]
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
        return build("sheets", "v4", credentials=credentials)

    def upsert_row(self, notice, status: str, reason: str, existing_row: int | None = None) -> int:
        service = self.authenticate()
        row_number = existing_row or 2
        values = [[notice.title, notice.company or "", str(notice.deadline or ""), status, reason]]
        sheet_range = f"Notices!A{row_number}:E{row_number}"
        service.spreadsheets().values().update(
            spreadsheetId=self.settings.google_sheet_id,
            range=sheet_range,
            valueInputOption="RAW",
            body={"values": values},
        ).execute()
        return row_number
