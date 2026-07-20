# backend/tests/test_stats.py
from datetime import datetime, timedelta
from app.models import Item
from app.stats import spend_under_management, total_savings, spend_by_category, top_vendors_by_spend, upcoming_renewals


def _item(vendor, amount, type_, mode, status="active", due_date=None):
    return Item(
        vendor=vendor, amount=amount, type=type_, mode=mode, source="gmail",
        due_date=due_date, status=status, dedupe_key=f"{vendor.lower()}:{type_}",
    )


def test_spend_under_management_splits_by_mode(db_session):
    db_session.add_all([
        _item("Netflix", 15.99, "subscription", "personal"),
        _item("GitHub", 4.0, "subscription", "team"),
    ])
    db_session.commit()

    result = spend_under_management(db_session)

    assert result == {"personal": 15.99, "team": 4.0, "total": 19.99}


def test_total_savings_sums_only_approved_cancel_items(db_session):
    db_session.add_all([
        _item("Notion", 8.0, "subscription", "personal", status="approved_cancel"),
        _item("Netflix", 15.99, "subscription", "personal", status="active"),
    ])
    db_session.commit()

    assert total_savings(db_session) == 8.0


def test_spend_by_category_groups_by_type(db_session):
    db_session.add_all([
        _item("Netflix", 15.99, "subscription", "personal"),
        _item("Gemini API", 2.5, "api_credits", "team"),
    ])
    db_session.commit()

    result = spend_by_category(db_session)

    assert result == {"subscription": 15.99, "api_credits": 2.5}


def test_top_vendors_by_spend_orders_descending(db_session):
    db_session.add_all([
        _item("Netflix", 15.99, "subscription", "personal"),
        _item("AWS", 40.0, "subscription", "team"),
    ])
    db_session.commit()

    result = top_vendors_by_spend(db_session, limit=5)

    assert result[0]["vendor"] == "AWS"
    assert result[1]["vendor"] == "Netflix"


def test_upcoming_renewals_filters_within_window(db_session):
    db_session.add_all([
        _item("Netflix", 15.99, "subscription", "personal", due_date=datetime.utcnow() + timedelta(days=5)),
        _item("Domain", 12.98, "domain", "team", due_date=datetime.utcnow() + timedelta(days=60)),
    ])
    db_session.commit()

    result = upcoming_renewals(db_session, days=30)

    assert len(result) == 1
    assert result[0]["vendor"] == "Netflix"
