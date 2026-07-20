# backend/app/collectors/base.py
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass
class CollectedItem:
    vendor: str
    amount: float | None
    type: str
    mode: str
    source: str
    due_date: datetime | None
    dedupe_key: str
    ambiguous: bool = False


class Collector(Protocol):
    def collect(self) -> list[CollectedItem]:
        ...
