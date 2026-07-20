# backend/app/collectors/gmail_auth.py
from __future__ import annotations
import base64
import os
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]
TOKEN_PATH = os.environ.get("GMAIL_TOKEN_PATH", "gmail_token.json")
CLIENT_SECRET_PATH = os.environ.get("GMAIL_CLIENT_SECRET_PATH", "gmail_client_secret.json")


def get_credentials() -> Credentials:
    creds = None
    if os.path.exists(TOKEN_PATH):
        creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(CLIENT_SECRET_PATH, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(TOKEN_PATH, "w") as f:
            f.write(creds.to_json())
    return creds


def build_gmail_service():
    return build("gmail", "v1", credentials=get_credentials())


def _extract_body(payload: dict) -> str:
    if "body" in payload and payload["body"].get("data"):
        return base64.urlsafe_b64decode(payload["body"]["data"]).decode("utf-8", errors="ignore")
    for part in payload.get("parts", []):
        text = _extract_body(part)
        if text:
            return text
    return ""


class RealGmailClient:
    """Adapts the Gmail API service to the GmailClient protocol. Run manually
    once against the throwaway Gmail account set up in Prerequisites — this
    class is infra, not unit-testable without a live OAuth session."""

    def __init__(self, service):
        self._service = service

    def search_receipts(self, query: str) -> list[dict]:
        result = self._service.users().messages().list(userId="me", q=query, maxResults=50).execute()
        messages = []
        for meta in result.get("messages", []):
            msg = self._service.users().messages().get(userId="me", id=meta["id"], format="full").execute()
            # Header field names are case-insensitive per RFC 5322 — normalize
            # to lowercase before lookup rather than assuming senders always
            # send "From"/"Date" with that exact casing.
            headers = {h["name"].lower(): h["value"] for h in msg["payload"]["headers"]}
            messages.append({
                "from": headers.get("from", "Unknown"),
                "body": _extract_body(msg["payload"]),
                "date": headers.get("date", ""),
            })
        return messages
