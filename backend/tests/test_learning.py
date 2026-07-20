# backend/tests/test_learning.py
from app.learning import record_user_action
from app.models import Item, Memory


def _make_notion_item():
    return Item(
        vendor="Notion", amount=8.0, type="subscription", mode="personal",
        source="gmail", due_date=None, status="cancel_candidate", dedupe_key="notion:x",
    )


def test_record_user_action_writes_preference_memory(db_session):
    item = _make_notion_item()
    db_session.add(item)
    db_session.commit()

    record_user_action(db_session, item, "dismissed_cancel")

    mem = db_session.query(Memory).one()
    assert mem.scope == "notion"
    assert "keeps Notion" in mem.content


def test_record_user_action_reinforces_on_repeat(db_session):
    item = _make_notion_item()
    db_session.add(item)
    db_session.commit()

    record_user_action(db_session, item, "dismissed_cancel")
    record_user_action(db_session, item, "dismissed_cancel")

    assert db_session.query(Memory).count() == 1
    mem = db_session.query(Memory).one()
    assert mem.weight == 1.3
