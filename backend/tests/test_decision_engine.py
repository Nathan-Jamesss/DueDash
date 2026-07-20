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


def test_decide_parses_valid_batch_json_response(db_session):
    item = _make_item()
    db_session.add(item)
    db_session.commit()

    response_json = json.dumps([{"index": 0, "verdict": "renew_now", "reasoning": "due soon, always renewed", "amount": 15.99}])
    provider = GeminiDecisionProvider(FakeGeminiClient([response_json]), db_session)

    outputs = provider.decide([DecisionInput(item=item, memories=[])])

    assert outputs == [DecisionOutput(item_id=item.id, verdict="renew_now", reasoning="due soon, always renewed", amount=15.99)]


def test_decide_makes_one_call_for_multiple_items(db_session):
    item1 = _make_item(vendor="Netflix")
    item2 = _make_item(vendor="Spotify")
    db_session.add_all([item1, item2])
    db_session.commit()

    response_json = json.dumps([
        {"index": 0, "verdict": "watch", "reasoning": "netflix ok", "amount": 15.99},
        {"index": 1, "verdict": "renew_now", "reasoning": "spotify due", "amount": 9.99},
    ])
    client = FakeGeminiClient([response_json])
    provider = GeminiDecisionProvider(client, db_session)

    outputs = provider.decide([
        DecisionInput(item=item1, memories=[]),
        DecisionInput(item=item2, memories=[]),
    ])

    assert client._calls == 1
    assert len(outputs) == 2
    assert outputs[0] == DecisionOutput(item_id=item1.id, verdict="watch", reasoning="netflix ok", amount=15.99)
    assert outputs[1] == DecisionOutput(item_id=item2.id, verdict="renew_now", reasoning="spotify due", amount=9.99)


def test_decide_returns_empty_list_without_calling_client_when_no_items(db_session):
    client = FakeGeminiClient([])
    provider = GeminiDecisionProvider(client, db_session)

    outputs = provider.decide([])

    assert outputs == []
    assert client._calls == 0


def test_decide_records_usage(db_session):
    from app.models import Usage
    item = _make_item()
    db_session.add(item)
    db_session.commit()

    response_json = json.dumps([{"index": 0, "verdict": "watch", "reasoning": "not due yet", "amount": 15.99}])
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

    response_json = json.dumps([{"index": 0, "verdict": "delete_forever", "reasoning": "bad", "amount": 1.0}])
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
