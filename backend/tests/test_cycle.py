# backend/tests/test_cycle.py
import json
from app.cycle import run_cycle
from app.decision_engine import GeminiDecisionProvider
from app.collectors.fixtures import DomainFixtureCollector
from app.models import Item, Decision


class FakeGeminiClient:
    def generate(self, prompt: str):
        return json.dumps([{"index": 0, "verdict": "renew_now", "reasoning": "due soon", "amount": 12.98}]), 100, 30


def test_run_cycle_ingests_and_decides(db_session):
    collectors = [DomainFixtureCollector(vendor="Namecheap (demo)", amount=12.98, days_until_due=3)]
    provider = GeminiDecisionProvider(FakeGeminiClient(), db_session)

    result = run_cycle(db_session, collectors, provider)

    assert result["ingested"] == 1
    assert result["decisions_made"] == 1
    assert db_session.query(Item).count() == 1
    assert db_session.query(Decision).count() == 1


def test_run_cycle_is_idempotent_on_repeated_collection(db_session):
    collectors = [DomainFixtureCollector(vendor="Namecheap (demo)", amount=12.98, days_until_due=3)]
    provider = GeminiDecisionProvider(FakeGeminiClient(), db_session)

    run_cycle(db_session, collectors, provider)
    run_cycle(db_session, collectors, provider)

    assert db_session.query(Item).count() == 1
