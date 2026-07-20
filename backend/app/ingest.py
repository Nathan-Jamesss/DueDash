# backend/app/ingest.py
from __future__ import annotations
from sqlalchemy.orm import Session
from sqlalchemy import select
from app.models import Item
from app.collectors.base import CollectedItem

_TERMINAL_STATUSES = ("approved_cancel", "renewed", "topped_up")


def upsert_collected_item(session: Session, collected: CollectedItem) -> Item:
    existing = session.execute(
        select(Item).where(Item.dedupe_key == collected.dedupe_key)
    ).scalar_one_or_none()

    computed_status = "needs_review" if collected.ambiguous or collected.amount is None else "active"

    if existing is not None:
        existing.amount = collected.amount if collected.amount is not None else existing.amount
        existing.due_date = collected.due_date
        if existing.status not in _TERMINAL_STATUSES:
            existing.status = computed_status
        session.commit()
        return existing

    item = Item(
        vendor=collected.vendor,
        amount=collected.amount or 0.0,
        type=collected.type,
        mode=collected.mode,
        source=collected.source,
        due_date=collected.due_date,
        status=computed_status,
        dedupe_key=collected.dedupe_key,
    )
    session.add(item)
    session.commit()
    return item
