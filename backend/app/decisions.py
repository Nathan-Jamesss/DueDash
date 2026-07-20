# backend/app/decisions.py
from __future__ import annotations
from sqlalchemy.orm import Session
from app.models import Item, Decision
from app.decision_engine import DecisionOutput

VERDICT_TO_ITEM_STATUS = {
    "renew_now": "pending_payment",
    "topup_now": "pending_payment",
    "watch": "active",
    "cancel_candidate": "cancel_candidate",
}


def persist_decision(session: Session, output: DecisionOutput) -> Decision:
    decision = Decision(item_id=output.item_id, verdict=output.verdict, reasoning=output.reasoning, amount=output.amount)
    session.add(decision)

    item = session.get(Item, output.item_id)
    item.status = VERDICT_TO_ITEM_STATUS[output.verdict]

    session.commit()
    return decision
