# backend/app/collectors/gmail.py
from __future__ import annotations
import re
from datetime import datetime
from email.utils import parseaddr, parsedate_to_datetime
from typing import Protocol
from app.collectors.base import CollectedItem

AMOUNT_RE = re.compile(r"\$\s?(\d+\.\d{2})")
DATE_RE = re.compile(r"(?:renews?|due|expires?) on ([A-Za-z]+ \d{1,2}, \d{4})", re.IGNORECASE)
TEAM_VENDOR_HINTS = {"github", "vercel", "aws", "namecheap", "godaddy", "digitalocean", "openai"}


class GmailClient(Protocol):
    def search_receipts(self, query: str) -> list[dict]:
        ...


def parse_receipt_email(vendor: str, body: str, received_at: datetime) -> CollectedItem:
    amount_match = AMOUNT_RE.search(body)
    date_match = DATE_RE.search(body)

    amount = float(amount_match.group(1)) if amount_match else None
    due_date = None
    if date_match:
        try:
            due_date = datetime.strptime(date_match.group(1), "%B %d, %Y")
        except ValueError:
            due_date = None

    mode = "team" if vendor.lower() in TEAM_VENDOR_HINTS else "personal"
    billing_cycle = received_at.strftime("%Y-%m")

    return CollectedItem(
        vendor=vendor,
        amount=amount,
        type="subscription",
        mode=mode,
        source="gmail",
        due_date=due_date,
        dedupe_key=f"{vendor.lower()}:{billing_cycle}",
        ambiguous=amount is None,
    )


class GmailCollector:
    def __init__(self, client: GmailClient):
        self._client = client

    def collect(self) -> list[CollectedItem]:
        messages = self._client.search_receipts("subject:(receipt OR invoice OR renewal OR payment)")
        results = []
        for msg in messages:
            received_at = parsedate_to_datetime(msg["date"])
            display_name, email_addr = parseaddr(msg["from"])
            vendor = display_name or email_addr
            results.append(parse_receipt_email(vendor, msg["body"], received_at))
        return results
