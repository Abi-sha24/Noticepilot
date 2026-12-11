from __future__ import annotations

import email
from email.message import Message
from email.policy import default
from pathlib import Path
from typing import Iterable

from pydantic import BaseModel, ConfigDict


class EmailMessage(BaseModel):
    model_config = ConfigDict(frozen=True)

    message_id: str
    subject: str
    sender: str
    body_text: str
    attachment_text: str = ""

    @property
    def text(self) -> str:
        return f"Subject: {self.subject}\nFrom: {self.sender}\n\n{self.body_text}\n{self.attachment_text}".strip()


def parse_eml(path: str | Path) -> EmailMessage:
    with Path(path).open("rb") as handle:
        message: Message = email.message_from_binary_file(handle, policy=default)
    body_parts: list[str] = []
    attachments: list[str] = []
    for part in message.walk():
        if part.is_multipart():
            continue
        filename = part.get_filename()
        payload = part.get_payload(decode=True)
        if not payload:
            continue
        if filename:
            if filename.lower().endswith(".pdf"):
                try:
                    from io import BytesIO
                    from pypdf import PdfReader

                    reader = PdfReader(BytesIO(payload))
                    pdf_text = "\n".join(page.extract_text() or "" for page in reader.pages)
                    attachments.append(f"Attachment {filename}:\n{pdf_text}")
                except Exception as exc:
                    attachments.append(f"Attachment {filename}: PDF extraction failed ({type(exc).__name__})")
            else:
                attachments.append(f"Attachment {filename}: unsupported attachment type")
        elif part.get_content_type() == "text/plain":
            body_parts.append(payload.decode(part.get_content_charset() or "utf-8", errors="replace"))
    message_id = str(message.get("Message-ID") or Path(path).stem)
    return EmailMessage(
        message_id=message_id,
        subject=str(message.get("Subject") or ""),
        sender=str(message.get("From") or ""),
        body_text="\n".join(body_parts),
        attachment_text="\n".join(attachments),
    )


def load_eml_directory(directory: str | Path) -> Iterable[EmailMessage]:
    return (parse_eml(path) for path in sorted(Path(directory).glob("*.eml")))


class GmailSource:
    """Read-only Gmail adapter. OAuth and Gmail API dependencies are lazy-loaded."""

    def __init__(self, settings):
        self.settings = settings

    def authenticate(self):
        import os
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build

        scopes = ["https://www.googleapis.com/auth/gmail.readonly"]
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
        return build("gmail", "v1", credentials=credentials)

    def get_messages(self) -> list[EmailMessage]:
        service = self.authenticate()
        query = f'label:"{self.settings.gmail_label}" -label:TRASH'
        messages: list[EmailMessage] = []
        page_token = None
        while True:
            response = service.users().messages().list(
                userId="me", q=query, pageToken=page_token
            ).execute()
            for item in response.get("messages", []):
                data = service.users().messages().get(
                    userId="me", id=item["id"], format="full"
                ).execute()
                payload = data.get("payload", {})
                headers = {h["name"].lower(): h["value"] for h in payload.get("headers", [])}
                body_parts: list[str] = []
                attachment_parts: list[str] = []

                def walk(part):
                    mime_type = part.get("mimeType", "")
                    body = part.get("body", {})
                    data64 = body.get("data")
                    if data64:
                        import base64
                        decoded = base64.urlsafe_b64decode(
                            data64 + "=" * (-len(data64) % 4)
                        )
                        if mime_type == "text/plain":
                            body_parts.append(decoded.decode("utf-8", "replace"))
                        elif mime_type == "application/pdf":
                            try:
                                from io import BytesIO
                                from pypdf import PdfReader
                                reader = PdfReader(BytesIO(decoded))
                                attachment_parts.append("\n".join(page.extract_text() or "" for page in reader.pages))
                            except Exception as exc:
                                attachment_parts.append(f"PDF extraction failed ({type(exc).__name__})")
                    attachment_id = body.get("attachmentId")
                    filename = part.get("filename", "")
                    if mime_type == "application/pdf" and attachment_id:
                        try:
                            attachment = service.users().messages().attachments().get(
                                userId="me", messageId=data["id"], id=attachment_id
                            ).execute()
                            import base64
                            from io import BytesIO
                            from pypdf import PdfReader
                            encoded = attachment.get("data", "")
                            pdf_bytes = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4))
                            reader = PdfReader(BytesIO(pdf_bytes))
                            text = "\n".join(page.extract_text() or "" for page in reader.pages)
                            attachment_parts.append(f"Attachment {filename}:\n{text}")
                        except Exception as exc:
                            attachment_parts.append(f"Attachment {filename}: PDF extraction failed ({type(exc).__name__})")
                    for child in part.get("parts", []):
                        walk(child)

                walk(payload)
                messages.append(EmailMessage(
                    message_id=data["id"],
                    subject=headers.get("subject", ""),
                    sender=headers.get("from", ""),
                    body_text="\n".join(body_parts),
                    attachment_text="\n".join(attachment_parts),
                ))
            page_token = response.get("nextPageToken")
            if not page_token:
                break
        return messages
