# backend/app/memory.py
from __future__ import annotations
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import select
from app.models import Memory, Item

STALENESS_DAYS = 90
MIN_WEIGHT_TO_KEEP = 0.15
DECAY_PER_DAY = 0.01


def write_memory(session: Session, kind: str, scope: str, content: str, weight: float = 1.0) -> Memory:
    memory = Memory(
        kind=kind, scope=scope, content=content, weight=weight,
        last_used_at=datetime.utcnow(), created_at=datetime.utcnow(),
    )
    session.add(memory)
    session.commit()
    return memory


def reinforce_memory(session: Session, kind: str, scope: str, content: str) -> Memory:
    existing = session.execute(
        select(Memory).where(Memory.kind == kind, Memory.scope == scope, Memory.content == content)
    ).scalar_one_or_none()
    if existing is not None:
        existing.weight = min(3.0, existing.weight + 0.3)
        existing.last_used_at = datetime.utcnow()
        session.commit()
        return existing
    return write_memory(session, kind, scope, content)


def recall_memories(session: Session, item: Item, token_budget: int = 500) -> list[Memory]:
    vendor_scope = item.vendor.lower()
    category_scope = item.type

    candidates = session.execute(
        select(Memory).order_by(Memory.weight.desc(), Memory.last_used_at.desc())
    ).scalars().all()

    def relevance(mem: Memory) -> tuple[int, float]:
        if mem.scope.lower() == vendor_scope:
            priority = 0
        elif mem.scope == category_scope:
            priority = 1
        elif mem.scope == "global":
            priority = 2
        else:
            priority = 3
        return (priority, -mem.weight)

    ranked = sorted(candidates, key=relevance)

    selected: list[Memory] = []
    used_chars = 0
    char_budget = token_budget * 4
    for mem in ranked:
        cost = len(mem.content)
        if used_chars + cost > char_budget:
            continue
        selected.append(mem)
        used_chars += cost

    for mem in selected:
        mem.last_used_at = datetime.utcnow()
    session.commit()

    return selected


def prune_memories(session: Session) -> int:
    cutoff = datetime.utcnow() - timedelta(days=STALENESS_DAYS)
    stale_candidates = session.execute(select(Memory).where(Memory.last_used_at < cutoff)).scalars().all()

    removed = 0
    for mem in stale_candidates:
        days_unused = (datetime.utcnow() - mem.last_used_at).days
        decayed_weight = mem.weight - (DECAY_PER_DAY * days_unused)
        if decayed_weight < MIN_WEIGHT_TO_KEEP:
            session.delete(mem)
            removed += 1
        else:
            mem.weight = decayed_weight
    session.commit()
    return removed
