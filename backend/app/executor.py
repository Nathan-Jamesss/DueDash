# backend/app/executor.py
from __future__ import annotations
from datetime import datetime
from sqlalchemy.orm import Session
from app.models import Item, Transaction
from app.prava_client import PravaClientProtocol

SPEND_LIMIT_DEFAULT = 100.0


class PaymentDeclinedError(Exception):
    pass


def prepare_payment(prava: PravaClientProtocol, session: Session, item: Item, spend_limit: float = SPEND_LIMIT_DEFAULT) -> dict:
    """Creates the Prava session for a renew_now/topup_now item. Returns the
    iframe_url the frontend opens for the user's passkey-approved card entry.
    Does not move money — that only happens once complete_payment() runs
    after the user finishes the passkey flow."""
    if item.amount > spend_limit:
        item.status = "needs_attention"
        session.commit()
        raise PaymentDeclinedError(f"amount {item.amount} exceeds spend limit {spend_limit}")

    prava_session = prava.create_session(merchant=item.vendor, amount=item.amount, order_ref=f"item-{item.id}")
    item.status = "awaiting_passkey"
    session.commit()
    return {"session_id": prava_session.session_id, "iframe_url": prava_session.iframe_url}


def complete_payment(prava: PravaClientProtocol, session: Session, item: Item, prava_session_id: str, spend_limit: float = SPEND_LIMIT_DEFAULT) -> Transaction:
    """Called after the frontend reports the user completed the passkey +
    card-entry flow. Polls for credentials, reports the outcome, and logs
    the transaction. On decline, marks needs_attention rather than retrying."""
    result = prava.get_payment_result(prava_session_id)

    if result.status != "awaiting_result" or result.token is None:
        prava.report_status(prava_session_id, "DECLINED")
        item.status = "needs_attention"
        session.commit()
        raise PaymentDeclinedError(f"unexpected payment result status: {result.status}")

    prava.report_status(prava_session_id, "APPROVED")

    txn = Transaction(
        item_id=item.id, prava_txn_id=prava_session_id, amount=item.amount, status="real",
        spend_limit_remaining=spend_limit - item.amount, created_at=datetime.utcnow(),
    )
    session.add(txn)
    item.status = "renewed" if item.type != "api_credits" else "topped_up"
    session.commit()
    return txn
