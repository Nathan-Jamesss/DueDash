# backend/scripts/seed_gmail_inbox.py
"""One-off script: inserts realistic subscription-receipt emails directly
into a throwaway Gmail account via the Gmail API, so GmailCollector has
real content to parse without waiting on real vendors to actually email.

CAUTION: running OAuth + API-driven email insertion immediately against a
brand-new Gmail account reads as bot activity to Google's abuse detection
and can get the account disabled outright (confirmed the hard way during
this project's own build). If reusing this script, let the throwaway
account age and be used normally (manual login, some browsing) for a
while first, and request only gmail.readonly unless this script is
actually needed — this requires gmail.insert too, which raises risk.

Requires gmail_client_secret.json + a completed OAuth consent (gmail_token.json)
— see app/collectors/gmail_auth.py. Add gmail.insert to SCOPES there before
running this script; it is not requested by default.

Run with: python -m scripts.seed_gmail_inbox
"""
from __future__ import annotations
import base64
from email.mime.text import MIMEText
from email.utils import formataddr
from app.collectors.gmail_auth import build_gmail_service

DEMO_RECEIPTS = [
    ("Netflix", "netflix@example.com", "Your Netflix payment receipt",
     "Your Netflix subscription renews on August 15, 2026 for $15.99."),
    ("Spotify", "no-reply@spotify.com", "Spotify Premium receipt",
     "Your Spotify Premium subscription renews on August 20, 2026 for $9.99."),
    ("Notion", "team@makenotion.com", "Your Notion invoice",
     "Your Notion Plus subscription renews on August 12, 2026 for $8.00."),
    ("Vercel", "billing@vercel.com", "Vercel invoice",
     "Your Vercel Pro invoice: $20.00 due on August 9, 2026."),
]


def build_raw_message(display_name: str, sender: str, to: str, subject: str, body: str) -> str:
    msg = MIMEText(body)
    msg["To"] = to
    msg["From"] = formataddr((display_name, sender))
    msg["Subject"] = subject
    return base64.urlsafe_b64encode(msg.as_bytes()).decode()


def main() -> None:
    service = build_gmail_service()
    profile = service.users().getProfile(userId="me").execute()
    to_address = profile["emailAddress"]

    for display_name, sender, subject, body in DEMO_RECEIPTS:
        raw = build_raw_message(display_name, sender, to_address, subject, body)
        service.users().messages().insert(
            userId="me", body={"raw": raw, "labelIds": ["INBOX", "UNREAD"]}
        ).execute()
        print(f"Inserted: {subject}")

    print(f"Seeded {len(DEMO_RECEIPTS)} receipt emails into {to_address}.")


if __name__ == "__main__":
    main()
