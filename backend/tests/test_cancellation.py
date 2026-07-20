# backend/tests/test_cancellation.py
from app.cancellation import approve_cancel, dismiss_cancel
from app.models import Item, Memory


def _make_cancel_candidate():
    return Item(
        vendor="Notion", amount=8.0, type="subscription", mode="personal",
        source="gmail", due_date=None, status="cancel_candidate", dedupe_key="notion:x",
    )


def test_approve_cancel_updates_status_and_records_memory(db_session):
    item = _make_cancel_candidate()
    db_session.add(item)
    db_session.commit()

    approve_cancel(db_session, item)

    assert item.status == "approved_cancel"
    mem = db_session.query(Memory).one()
    assert "cancels Notion" in mem.content


def test_dismiss_cancel_reactivates_item_and_records_memory(db_session):
    item = _make_cancel_candidate()
    db_session.add(item)
    db_session.commit()

    dismiss_cancel(db_session, item)

    assert item.status == "active"
    mem = db_session.query(Memory).one()
    assert "keeps Notion" in mem.content
