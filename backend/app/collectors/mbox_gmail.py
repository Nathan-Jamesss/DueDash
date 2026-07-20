# backend/app/collectors/mbox_gmail.py
from __future__ import annotations
import mailbox
from email.message import Message
from email.utils import parseaddr, parsedate_to_datetime
from app.collectors.base import CollectedItem
from app.collectors.gmail import parse_receipt_email

RECEIPT_KEYWORDS = ("receipt", "invoice", "renewal", "payment")


def _extract_body(message: Message) -> str:
    if message.is_multipart():
        for part in message.walk():
            if part.get_content_type() == "text/plain":
                payload = part.get_payload(decode=True)
                if payload:
                    return payload.decode(part.get_content_charset() or "utf-8", errors="ignore")
        return ""
    payload = message.get_payload(decode=True)
    if payload:
        return payload.decode(message.get_content_charset() or "utf-8", errors="ignore")
    return message.get_payload() or ""


class MboxGmailCollector:
    """Reads real Gmail data from a downloaded Google Takeout .mbox export
    and runs it through the same parse_receipt_email logic as the live
    GmailCollector. Proves the parser against genuine Gmail content
    without a live OAuth connection — the throwaway account behind this
    export was disabled by Google's abuse detection after live
    verification (see README's 'What's real vs. seeded' section)."""

    def __init__(self, mbox_path: str):
        self._mbox_path = mbox_path

    def collect(self) -> list[CollectedItem]:
        box = mailbox.mbox(self._mbox_path)
        results = []
        for message in box:
            subject = (message.get("subject") or "").lower()
            if not any(keyword in subject for keyword in RECEIPT_KEYWORDS):
                continue

            display_name, email_addr = parseaddr(message.get("from") or "")
            vendor = display_name or email_addr
            received_at = parsedate_to_datetime(message.get("date") or "")
            body = _extract_body(message)

            results.append(parse_receipt_email(vendor, body, received_at))
        return results
