# backend/tests/test_memory.py
from datetime import datetime, timedelta
from app.memory import write_memory, reinforce_memory, recall_memories, prune_memories
from app.models import Memory, Item


def _make_item(vendor="Netflix", type_="subscription"):
    return Item(
        vendor=vendor, amount=15.99, type=type_, mode="personal", source="gmail",
        due_date=None, status="active", dedupe_key=f"{vendor.lower()}:x",
    )


def test_write_memory_persists(db_session):
    mem = write_memory(db_session, kind="preference", scope="netflix", content="user always keeps this")
    assert mem.id is not None
    assert db_session.query(Memory).count() == 1


def test_reinforce_memory_increases_weight_instead_of_duplicating(db_session):
    write_memory(db_session, "preference", "netflix", "user always keeps this", weight=1.0)
    reinforce_memory(db_session, "preference", "netflix", "user always keeps this")

    assert db_session.query(Memory).count() == 1
    mem = db_session.query(Memory).one()
    assert mem.weight == 1.3


def test_recall_prioritizes_vendor_scoped_memory_over_global(db_session):
    item = _make_item(vendor="Netflix")
    db_session.add(item)
    db_session.commit()

    write_memory(db_session, "preference", "global", "generic note", weight=1.0)
    write_memory(db_session, "preference", "netflix", "user always keeps Netflix", weight=1.0)

    recalled = recall_memories(db_session, item, token_budget=500)

    assert recalled[0].scope == "netflix"


def test_recall_respects_token_budget(db_session):
    item = _make_item(vendor="Netflix")
    db_session.add(item)
    db_session.commit()

    write_memory(db_session, "preference", "netflix", "x" * 3000, weight=2.0)
    write_memory(db_session, "preference", "netflix", "short note", weight=1.0)

    recalled = recall_memories(db_session, item, token_budget=10)

    total_chars = sum(len(m.content) for m in recalled)
    assert total_chars <= 40


def test_prune_removes_stale_low_weight_memories(db_session):
    mem = write_memory(db_session, "vendor_pattern", "spotify", "typically $9.99 monthly", weight=0.2)
    mem.last_used_at = datetime.utcnow() - timedelta(days=200)
    db_session.commit()

    removed = prune_memories(db_session)

    assert removed == 1
    assert db_session.query(Memory).count() == 0


def test_prune_keeps_stale_but_high_weight_memories(db_session):
    mem = write_memory(db_session, "vendor_pattern", "aws", "usually $40/mo", weight=2.5)
    mem.last_used_at = datetime.utcnow() - timedelta(days=200)
    db_session.commit()

    removed = prune_memories(db_session)

    assert removed == 0
    assert db_session.query(Memory).count() == 1
