# backend/app/cancellation.py
from __future__ import annotations
from sqlalchemy.orm import Session
from app.models import Item
from app.learning import record_user_action


def approve_cancel(session: Session, item: Item) -> Item:
    item.status = "approved_cancel"
    session.commit()
    record_user_action(session, item, "approved_cancel")
    return item


def dismiss_cancel(session: Session, item: Item) -> Item:
    item.status = "active"
    session.commit()
    record_user_action(session, item, "dismissed_cancel")
    return item
