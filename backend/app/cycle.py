# backend/app/cycle.py
from __future__ import annotations
from sqlalchemy.orm import Session
from app.collectors.base import Collector
from app.ingest import upsert_collected_item
from app.memory import recall_memories
from app.decision_engine import GeminiDecisionProvider, DecisionInput
from app.decisions import persist_decision
from app.models import Item


def run_cycle(session: Session, collectors: list[Collector], decision_provider: GeminiDecisionProvider) -> dict:
    """One perceive -> recall -> decide cycle. Execution (the Prava payment)
    is a separate, user-triggered step gated by passkey approval — this
    cycle only produces verdicts, it never moves money."""
    ingested = 0
    for collector in collectors:
        for collected in collector.collect():
            upsert_collected_item(session, collected)
            ingested += 1

    active_items = session.query(Item).filter(Item.status.in_(["active", "pending_payment", "needs_attention"])).all()

    decision_inputs = [DecisionInput(item=item, memories=recall_memories(session, item)) for item in active_items]

    decisions_made = 0
    if decision_inputs:
        outputs = decision_provider.decide(decision_inputs)
        for output in outputs:
            persist_decision(session, output)
            decisions_made += 1

    return {"ingested": ingested, "decisions_made": decisions_made}
