# backend/tests/test_ingest.py
from datetime import datetime, timedelta
from app.collectors.base import CollectedItem
from app.ingest import upsert_collected_item
from app.models import Item


def test_upsert_creates_new_item(db_session):
    collected = CollectedItem(
        vendor="Netflix", amount=15.99, type="subscription", mode="personal",
        source="gmail", due_date=datetime.utcnow() + timedelta(days=5),
        dedupe_key="netflix:2026-08",
    )
    item = upsert_collected_item(db_session, collected)
    assert item.id is not None
    assert db_session.query(Item).count() == 1


def test_upsert_updates_existing_item_same_dedupe_key(db_session):
    first = CollectedItem(
        vendor="Netflix", amount=15.99, type="subscription", mode="personal",
        source="gmail", due_date=datetime.utcnow(), dedupe_key="netflix:2026-08",
    )
    upsert_collected_item(db_session, first)

    second = CollectedItem(
        vendor="Netflix", amount=17.99, type="subscription", mode="personal",
        source="gmail", due_date=datetime.utcnow() + timedelta(days=30),
        dedupe_key="netflix:2026-08",
    )
    upsert_collected_item(db_session, second)

    assert db_session.query(Item).count() == 1
    updated = db_session.query(Item).filter_by(dedupe_key="netflix:2026-08").one()
    assert updated.amount == 17.99


def test_upsert_flags_ambiguous_as_needs_review(db_session):
    collected = CollectedItem(
        vendor="Unknown Vendor", amount=None, type="subscription", mode="personal",
        source="gmail", due_date=None, dedupe_key="unknown:2026-08", ambiguous=True,
    )
    item = upsert_collected_item(db_session, collected)
    assert item.status == "needs_review"
