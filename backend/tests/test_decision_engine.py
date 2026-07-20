# backend/tests/test_decision_engine.py
import json
import pytest
from app.decision_engine import GeminiDecisionProvider, DecisionInput, DecisionOutput
from app.models import Item


class FakeGeminiClient:
    def __init__(self, responses: list[str]):
        self._responses = responses
        self._calls = 0

    def generate(self, prompt: str) -> tuple[str, int, int]:
        text = self._responses[self._calls]
        self._calls += 1
        return text, 120, 40


def _make_item(vendor="Netflix", status="active"):
    return Item(
        vendor=vendor, amount=15.99, type="subscription", mode="personal",
        source="gmail", due_date=None, status=status, dedupe_key=f"{vendor.lower()}:x",
    )


def test_decide_parses_valid_json_response(db_session):
    item = _make_item()
    db_session.add(item)
    db_session.commit()

    response_json = json.dumps({"verdict": "renew_now", "reasoning": "due soon, always renewed", "amount": 15.99})
    provider = GeminiDecisionProvider(FakeGeminiClient([response_json]), db_session)

    outputs = provider.decide([DecisionInput(item=item, memories=[])])

    assert outputs == [DecisionOutput(item_id=item.id, verdict="renew_now", reasoning="due soon, always renewed", amount=15.99)]


def test_decide_records_usage(db_session):
    from app.models import Usage
    item = _make_item()
    db_session.add(item)
    db_session.commit()

    response_json = json.dumps({"verdict": "watch", "reasoning": "not due yet", "amount": 15.99})
    provider = GeminiDecisionProvider(FakeGeminiClient([response_json]), db_session)

    provider.decide([DecisionInput(item=item, memories=[])])

    assert db_session.query(Usage).count() == 1
    usage = db_session.query(Usage).one()
    assert usage.prompt_tokens == 120
    assert usage.candidates_tokens == 40


def test_decide_rejects_invalid_verdict(db_session):
    item = _make_item()
    db_session.add(item)
    db_session.commit()

    response_json = json.dumps({"verdict": "delete_forever", "reasoning": "bad", "amount": 1.0})
    provider = GeminiDecisionProvider(FakeGeminiClient([response_json]), db_session)

    with pytest.raises(ValueError):
        provider.decide([DecisionInput(item=item, memories=[])])


def test_key_pool_starts_on_first_key():
    from app.decision_engine import GeminiKeyPool
    pool = GeminiKeyPool(["key-a", "key-b", "key-c"])
    assert pool.current_key() == "key-a"
    assert pool.size() == 3


def test_key_pool_rotate_advances_and_wraps():
    from app.decision_engine import GeminiKeyPool
    pool = GeminiKeyPool(["key-a", "key-b"])
    assert pool.rotate() == "key-b"
    assert pool.current_key() == "key-b"
    assert pool.rotate() == "key-a"


def test_key_pool_rejects_empty_key_list():
    from app.decision_engine import GeminiKeyPool
    with pytest.raises(ValueError):
        GeminiKeyPool([])
