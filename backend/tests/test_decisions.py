# backend/tests/test_decisions.py
from app.decisions import persist_decision
from app.decision_engine import DecisionOutput
from app.models import Item, Decision


def test_persist_decision_creates_row_and_updates_item_status(db_session):
    item = Item(
        vendor="Netflix", amount=15.99, type="subscription", mode="personal",
        source="gmail", due_date=None, status="active", dedupe_key="netflix:x",
    )
    db_session.add(item)
    db_session.commit()

    output = DecisionOutput(item_id=item.id, verdict="renew_now", reasoning="due soon", amount=15.99)
    persist_decision(db_session, output)

    assert db_session.query(Decision).count() == 1
    refreshed = db_session.get(Item, item.id)
    assert refreshed.status == "pending_payment"


def test_persist_decision_cancel_candidate_status(db_session):
    item = Item(
        vendor="Notion", amount=8.0, type="subscription", mode="personal",
        source="gmail", due_date=None, status="active", dedupe_key="notion:x",
    )
    db_session.add(item)
    db_session.commit()

    output = DecisionOutput(item_id=item.id, verdict="cancel_candidate", reasoning="unused 60 days", amount=8.0)
    persist_decision(db_session, output)

    refreshed = db_session.get(Item, item.id)
    assert refreshed.status == "cancel_candidate"
