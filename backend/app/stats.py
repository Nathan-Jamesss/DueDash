# backend/app/stats.py
from __future__ import annotations
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from app.models import Item


def spend_under_management(session: Session) -> dict:
    personal = session.execute(
        select(func.coalesce(func.sum(Item.amount), 0.0)).where(Item.mode == "personal", Item.status.notin_(["approved_cancel"]))
    ).scalar_one()
    team = session.execute(
        select(func.coalesce(func.sum(Item.amount), 0.0)).where(Item.mode == "team", Item.status.notin_(["approved_cancel"]))
    ).scalar_one()
    return {"personal": round(personal, 2), "team": round(team, 2), "total": round(personal + team, 2)}


def total_savings(session: Session) -> float:
    total = session.execute(
        select(func.coalesce(func.sum(Item.amount), 0.0)).where(Item.status == "approved_cancel")
    ).scalar_one()
    return round(total, 2)


def spend_by_category(session: Session) -> dict:
    rows = session.execute(
        select(Item.type, func.sum(Item.amount)).where(Item.status.notin_(["approved_cancel"])).group_by(Item.type)
    ).all()
    return {category: round(amount, 2) for category, amount in rows}


def top_vendors_by_spend(session: Session, limit: int = 5) -> list[dict]:
    rows = session.execute(
        select(Item.vendor, func.sum(Item.amount))
        .where(Item.status.notin_(["approved_cancel"]))
        .group_by(Item.vendor)
        .order_by(func.sum(Item.amount).desc())
        .limit(limit)
    ).all()
    return [{"vendor": vendor, "amount": round(amount, 2)} for vendor, amount in rows]


def upcoming_renewals(session: Session, days: int = 30) -> list[dict]:
    cutoff = datetime.utcnow() + timedelta(days=days)
    rows = session.execute(
        select(Item).where(Item.due_date.is_not(None), Item.due_date <= cutoff, Item.status.notin_(["approved_cancel"]))
        .order_by(Item.due_date.asc())
    ).scalars().all()
    return [{"vendor": item.vendor, "amount": item.amount, "due_date": item.due_date.isoformat()} for item in rows]
