# backend/tests/collectors/test_gmail.py
from datetime import datetime
from app.collectors.gmail import parse_receipt_email, GmailCollector


def test_parse_receipt_extracts_amount_and_date():
    body = "Your Netflix subscription renews on August 15, 2026 for $15.99."
    item = parse_receipt_email("Netflix", body, datetime(2026, 7, 15))
    assert item.amount == 15.99
    assert item.due_date.strftime("%Y-%m-%d") == "2026-08-15"
    assert item.mode == "personal"
    assert item.ambiguous is False


def test_parse_receipt_flags_missing_amount_as_ambiguous():
    body = "Thanks for your recent purchase!"
    item = parse_receipt_email("Some Vendor", body, datetime(2026, 7, 15))
    assert item.amount is None
    assert item.ambiguous is True


def test_parse_receipt_routes_dev_vendor_to_team_mode():
    body = "Your GitHub invoice: $4.00 due on August 1, 2026."
    item = parse_receipt_email("GitHub", body, datetime(2026, 7, 1))
    assert item.mode == "team"


class FakeGmailClient:
    def search_receipts(self, query: str) -> list[dict]:
        return [
            {
                "from": "Netflix <netflix@example.com>",
                "body": "renews on August 15, 2026 for $15.99.",
                "date": "Wed, 15 Jul 2026 00:00:00 -0700",
            },
        ]


def test_gmail_collector_collects_from_client():
    collector = GmailCollector(FakeGmailClient())
    items = collector.collect()
    assert len(items) == 1
    assert items[0].vendor == "Netflix"


def test_gmail_collector_falls_back_to_email_address_when_no_display_name():
    class NoNameClient:
        def search_receipts(self, query: str) -> list[dict]:
            return [{
                "from": "billing@vercel.com",
                "body": "invoice: $20.00 due on August 9, 2026.",
                "date": "Mon, 20 Jul 2026 07:45:58 -0500",
            }]

    collector = GmailCollector(NoNameClient())
    items = collector.collect()
    assert items[0].vendor == "billing@vercel.com"
