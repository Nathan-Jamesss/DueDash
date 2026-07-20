# backend/app/learning.py
from __future__ import annotations
from sqlalchemy.orm import Session
from app.models import Item
from app.memory import reinforce_memory


def record_user_action(session: Session, item: Item, action: str) -> None:
    vendor_scope = item.vendor.lower()

    if action == "approved_cancel":
        content = f"user cancels {item.vendor} when flagged as unused"
    elif action == "dismissed_cancel":
        content = f"user keeps {item.vendor} even when flagged as unused"
    elif action == "approved_payment":
        content = f"user approves renewals for {item.vendor} without hesitation"
    else:
        raise ValueError(f"unknown action: {action}")

    reinforce_memory(session, kind="preference", scope=vendor_scope, content=content)
