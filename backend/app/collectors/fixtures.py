from __future__ import annotations
from datetime import datetime, timedelta
from app.collectors.base import CollectedItem


class DomainFixtureCollector:
    """Seeded demo item for the domain-renewal Prava execution flavor. No
    registrar account is wired up; source="fixture" keeps this visibly
    labeled as seeded rather than presented as a live registrar detection."""

    def __init__(self, vendor: str = "Namecheap (demo)", amount: float = 12.98, days_until_due: int = 3):
        self._vendor = vendor
        self._amount = amount
        self._days_until_due = days_until_due

    def collect(self) -> list[CollectedItem]:
        due_date = datetime.utcnow() + timedelta(days=self._days_until_due)
        return [CollectedItem(
            vendor=self._vendor, amount=self._amount, type="domain", mode="team",
            source="fixture", due_date=due_date,
            dedupe_key=f"domain-fixture:{self._vendor.lower()}", ambiguous=False,
        )]
