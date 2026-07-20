# backend/tests/test_executor.py
import pytest
from app.executor import prepare_payment, complete_payment, PaymentDeclinedError
from app.prava_client import PravaSession, PravaPaymentResult
from app.models import Item, Transaction


class FakePrava:
    def __init__(self, result_status="awaiting_result", token="tok_xyz"):
        self._result_status = result_status
        self._token = token
        self.reported = []

    def create_session(self, merchant, amount, order_ref):
        return PravaSession(session_id="sess_abc", iframe_url="https://sandbox.collect.prava.space/sess_abc", status="created")

    def get_payment_result(self, session_id):
        return PravaPaymentResult(status=self._result_status, token=self._token, dynamic_cvv="123" if self._token else None)

    def report_status(self, session_id, outcome):
        self.reported.append((session_id, outcome))

    def revoke_session(self, session_id):
        pass


def _make_item(amount=15.99, type_="subscription"):
    return Item(
        vendor="Netflix", amount=amount, type=type_, mode="personal", source="gmail",
        due_date=None, status="pending_payment", dedupe_key="netflix:x",
    )


def test_prepare_payment_creates_prava_session_and_marks_awaiting_passkey(db_session):
    item = _make_item()
    db_session.add(item)
    db_session.commit()

    result = prepare_payment(FakePrava(), db_session, item)

    assert result["session_id"] == "sess_abc"
    assert item.status == "awaiting_passkey"


def test_prepare_payment_rejects_amount_over_spend_limit(db_session):
    item = _make_item(amount=500.0)
    db_session.add(item)
    db_session.commit()

    with pytest.raises(PaymentDeclinedError):
        prepare_payment(FakePrava(), db_session, item, spend_limit=100.0)

    assert item.status == "needs_attention"


def test_complete_payment_logs_real_transaction_on_success(db_session):
    item = _make_item()
    db_session.add(item)
    db_session.commit()

    fake = FakePrava(result_status="awaiting_result", token="tok_xyz")
    txn = complete_payment(fake, db_session, item, "sess_abc", spend_limit=100.0)

    assert txn.status == "real"
    assert txn.prava_txn_id == "sess_abc"
    assert item.status == "renewed"
    assert fake.reported == [("sess_abc", "APPROVED")]
    assert db_session.query(Transaction).count() == 1


def test_complete_payment_marks_needs_attention_on_missing_token(db_session):
    item = _make_item()
    db_session.add(item)
    db_session.commit()

    fake = FakePrava(result_status="failed", token=None)

    with pytest.raises(PaymentDeclinedError):
        complete_payment(fake, db_session, item, "sess_abc", spend_limit=100.0)

    assert item.status == "needs_attention"
    assert fake.reported == [("sess_abc", "DECLINED")]


def test_complete_payment_marks_topped_up_for_api_credits(db_session):
    item = _make_item(amount=20.0, type_="api_credits")
    db_session.add(item)
    db_session.commit()

    complete_payment(FakePrava(), db_session, item, "sess_abc", spend_limit=100.0)

    assert item.status == "topped_up"
