# backend/app/collectors/usage_meter.py
from __future__ import annotations
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from app.models import Usage
from app.collectors.base import CollectedItem

GEMINI_PAID_RATE_PER_1K_TOKENS = 0.00015  # published Gemini Flash paid-tier rate, USD per 1K tokens


def record_usage(session: Session, model: str, prompt_tokens: int, candidates_tokens: int) -> Usage:
    total_tokens = prompt_tokens + candidates_tokens
    est_cost = (total_tokens / 1000) * GEMINI_PAID_RATE_PER_1K_TOKENS
    usage = Usage(
        ts=datetime.utcnow(), model=model, prompt_tokens=prompt_tokens,
        candidates_tokens=candidates_tokens, total_tokens=total_tokens, est_cost=est_cost,
    )
    session.add(usage)
    session.commit()
    return usage


def _current_month_totals(session: Session) -> tuple[int, float]:
    month_start = datetime.utcnow().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    total_tokens = session.execute(
        select(func.coalesce(func.sum(Usage.total_tokens), 0)).where(Usage.ts >= month_start)
    ).scalar_one()
    est_cost = session.execute(
        select(func.coalesce(func.sum(Usage.est_cost), 0.0)).where(Usage.ts >= month_start)
    ).scalar_one()
    return total_tokens, est_cost


class UsageMeterCollector:
    def __init__(self, session: Session, monthly_token_budget: int):
        self._session = session
        self._budget = monthly_token_budget

    def collect(self) -> list[CollectedItem]:
        total_tokens, est_cost = _current_month_totals(self._session)
        billing_cycle = datetime.utcnow().strftime("%Y-%m")
        return [CollectedItem(
            vendor="Gemini API", amount=round(est_cost, 4), type="api_credits", mode="team",
            source="usage_meter", due_date=None, dedupe_key=f"gemini-usage:{billing_cycle}", ambiguous=False,
        )]

    def remaining_budget_ratio(self) -> float:
        total_tokens, _ = _current_month_totals(self._session)
        if self._budget <= 0:
            return 0.0
        return max(0.0, round(1.0 - (total_tokens / self._budget), 6))
