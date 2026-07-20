# backend/tests/test_scheduler.py
import json
from app.scheduler import CycleScheduler
from app.collectors.fixtures import DomainFixtureCollector
from app.decision_engine import GeminiDecisionProvider
from app.models import Item


class FakeGeminiClient:
    def generate(self, prompt: str):
        return json.dumps([{"index": 0, "verdict": "watch", "reasoning": "not due yet", "amount": 12.98}]), 80, 20


def test_run_now_executes_cycle_synchronously(session_factory):
    collectors_factory = lambda session: [DomainFixtureCollector(days_until_due=20)]
    decision_factory = lambda session: GeminiDecisionProvider(FakeGeminiClient(), session)
    scheduler = CycleScheduler(collectors_factory, decision_factory, session_factory)

    result = scheduler.run_now()

    assert result["ingested"] == 1
    assert result["decisions_made"] == 1

    verify_session = session_factory()
    assert verify_session.query(Item).count() == 1
    verify_session.close()
