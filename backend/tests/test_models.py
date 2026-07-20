# backend/tests/test_models.py
from datetime import datetime, timedelta
from app.models import Item


def test_create_item_round_trip(db_session):
    item = Item(
        vendor="Netflix",
        amount=15.99,
        type="subscription",
        mode="personal",
        source="gmail",
        due_date=datetime.utcnow() + timedelta(days=5),
        status="active",
        dedupe_key="netflix:2026-08",
    )
    db_session.add(item)
    db_session.commit()

    fetched = db_session.query(Item).filter_by(dedupe_key="netflix:2026-08").one()
    assert fetched.vendor == "Netflix"
    assert fetched.amount == 15.99
    assert fetched.status == "active"
