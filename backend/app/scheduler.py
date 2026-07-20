# backend/app/scheduler.py
from __future__ import annotations
from typing import Callable
from sqlalchemy.orm import Session
from apscheduler.schedulers.background import BackgroundScheduler
from app.cycle import run_cycle
from app.collectors.base import Collector


class CycleScheduler:
    def __init__(
        self,
        collectors_factory: Callable[[Session], list[Collector]],
        decision_provider_factory: Callable[[Session], "GeminiDecisionProvider"],
        session_factory: Callable[[], Session],
        interval_seconds: int = 120,
    ):
        self._collectors_factory = collectors_factory
        self._decision_provider_factory = decision_provider_factory
        self._session_factory = session_factory
        self._scheduler = BackgroundScheduler()
        self._interval_seconds = interval_seconds

    def _run_once(self) -> dict:
        session = self._session_factory()
        try:
            collectors = self._collectors_factory(session)
            provider = self._decision_provider_factory(session)
            return run_cycle(session, collectors, provider)
        finally:
            session.close()

    def start(self) -> None:
        self._scheduler.add_job(self._run_once, "interval", seconds=self._interval_seconds, id="duedash_cycle")
        self._scheduler.start()

    def run_now(self) -> dict:
        return self._run_once()

    def shutdown(self) -> None:
        self._scheduler.shutdown(wait=False)
