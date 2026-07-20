# backend/tests/test_executor.py
import pytest
from app.executor import prepare_payment, complete_payment, PaymentDeclinedError
from app.prava_client import PravaSession, PravaPaymentResult, Transaction as PravaTransaction, LineItem
from app.models import Item, Transaction


class FakePrava:
    def __init__(self, result_status="awaiting_result", token="tok_xyz", txn_ref_id="li_ref_1"):
        self._result_status = result_status
        self._token = token
        self._txn_ref_id = txn_ref_id
        self.reported: list[tuple[str, str, str]] = []
        self.last_create_session_kwargs: dict | None = None

    def create_session(self, **kwargs):
        self.last_create_session_kwargs = kwargs
        return PravaSession(
            session_id="sess_abc", session_token="jwt_xyz",
            iframe_url="https://sandbox.collect.prava.space/sess_abc",
            order_id="order_1", expires_at="2026-07-20T12:00:00Z",
        )

    def get_payment_result(self, session_id):
        line_item = LineItem(
            txn_ref_id=self._txn_ref_id, total_amount="15.99", status=self._result_status,
            token=self._token if self._result_status == "awaiting_result" else None,
            dynamic_cvv="123" if self._token and self._result_status == "awaiting_result" else None,
        )
        return PravaPaymentResult(
            session_id=session_id, status=self._result_status,
            transactions=[PravaTransaction(txn_id="txn_1", status=self._result_status, line_items=[line_item])],
        )

    def report_status(self, session_id, txn_ref_id, txn_status):
        self.reported.append((session_id, txn_ref_id, txn_status))
        return {"status": "confirmed", "txn_ref_id": txn_ref_id, "txn_status": txn_status}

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

    fake = FakePrava()
    result = prepare_payment(fake, db_session, item)

    assert result["session_id"] == "sess_abc"
    assert item.status == "awaiting_passkey"
    assert fake.last_create_session_kwargs["merchant_name"] == "Netflix"
    assert fake.last_create_session_kwargs["amount"] == 15.99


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

    fake = FakePrava(result_status="awaiting_result", token="tok_xyz", txn_ref_id="li_ref_1")
    txn = complete_payment(fake, db_session, item, "sess_abc", spend_limit=100.0)

    assert txn.status == "real"
    assert txn.prava_txn_id == "li_ref_1"
    assert item.status == "renewed"
    assert fake.reported == [("sess_abc", "li_ref_1", "APPROVED")]
    assert db_session.query(Transaction).count() == 1


def test_complete_payment_marks_needs_attention_on_missing_token(db_session):
    item = _make_item()
    db_session.add(item)
    db_session.commit()

    fake = FakePrava(result_status="failed", token=None, txn_ref_id="li_ref_1")

    with pytest.raises(PaymentDeclinedError):
        complete_payment(fake, db_session, item, "sess_abc", spend_limit=100.0)

    assert item.status == "needs_attention"
    assert fake.reported == [("sess_abc", "li_ref_1", "DECLINED")]


def test_complete_payment_marks_topped_up_for_api_credits(db_session):
    item = _make_item(amount=20.0, type_="api_credits")
    db_session.add(item)
    db_session.commit()

    complete_payment(FakePrava(), db_session, item, "sess_abc", spend_limit=100.0)

    assert item.status == "topped_up"
