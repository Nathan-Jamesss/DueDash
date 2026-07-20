# backend/scripts/seed_demo_data.py
from __future__ import annotations
from datetime import datetime, timedelta
from typing import Callable
from sqlalchemy.orm import Session
from app.db import init_db, get_session
from app.collectors.base import CollectedItem
from app.ingest import upsert_collected_item
from app.collectors.usage_meter import record_usage

DEMO_RECEIPTS = [
    CollectedItem(
        vendor="Netflix", amount=15.99, type="subscription", mode="personal",
        source="gmail", due_date=datetime.utcnow() + timedelta(days=4), dedupe_key="netflix:2026-08",
    ),
    CollectedItem(
        vendor="Spotify", amount=9.99, type="subscription", mode="personal",
        source="gmail", due_date=datetime.utcnow() + timedelta(days=20), dedupe_key="spotify:2026-08",
    ),
    CollectedItem(
        vendor="Notion", amount=8.0, type="subscription", mode="personal",
        source="gmail", due_date=datetime.utcnow() + timedelta(days=12), dedupe_key="notion:2026-08",
    ),
    CollectedItem(
        vendor="Vercel", amount=20.0, type="subscription", mode="team",
        source="gmail", due_date=datetime.utcnow() + timedelta(days=9), dedupe_key="vercel:2026-08",
    ),
]


def seed(session_factory: Callable[[], Session]) -> int:
    session = session_factory()
    try:
        for receipt in DEMO_RECEIPTS:
            upsert_collected_item(session, receipt)
        record_usage(session, "gemini-2.5-flash", prompt_tokens=650_000, candidates_tokens=180_000)
    finally:
        session.close()
    return len(DEMO_RECEIPTS)


def main() -> None:
    init_db()
    count = seed(get_session)
    print(f"Seeded {count} demo items + baseline usage history.")


if __name__ == "__main__":
    main()
