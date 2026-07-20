# backend/app/executor.py
from __future__ import annotations
import re
from datetime import datetime
from sqlalchemy.orm import Session
from app.models import Item, Transaction
from app.prava_client import PravaClientProtocol

SPEND_LIMIT_DEFAULT = 100.0
DEMO_USER_ID_DEFAULT = "duedash-demo-user"
DEMO_USER_EMAIL_DEFAULT = "demo@duedash.app"


class PaymentDeclinedError(Exception):
    pass


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "vendor"


def prepare_payment(
    prava: PravaClientProtocol,
    session: Session,
    item: Item,
    spend_limit: float = SPEND_LIMIT_DEFAULT,
    user_id: str = DEMO_USER_ID_DEFAULT,
    user_email: str = DEMO_USER_EMAIL_DEFAULT,
) -> dict:
    """Creates the Prava session for a renew_now/topup_now item. Returns the
    iframe_url the frontend opens for the user's passkey-approved card entry.
    Does not move money — that only happens once complete_payment() runs
    after the user finishes the passkey flow."""
    if item.amount > spend_limit:
        item.status = "needs_attention"
        session.commit()
        raise PaymentDeclinedError(f"amount {item.amount} exceeds spend limit {spend_limit}")

    merchant_url = f"https://{_slugify(item.vendor)}.example"
    prava_session = prava.create_session(
        user_id=user_id,
        user_email=user_email,
        amount=item.amount,
        currency="USD",
        merchant_name=item.vendor,
        merchant_url=merchant_url,
        merchant_country="US",
        description=f"{item.vendor} — {item.type}",
        external_order_ref=f"item-{item.id}",
    )
    item.status = "awaiting_passkey"
    session.commit()
    return {
        "session_id": prava_session.session_id,
        "session_token": prava_session.session_token,
        "iframe_url": prava_session.iframe_url,
    }


def complete_payment(prava: PravaClientProtocol, session: Session, item: Item, prava_session_id: str, spend_limit: float = SPEND_LIMIT_DEFAULT) -> Transaction:
    """Called after the frontend reports the user completed the passkey +
    card-entry flow. Polls for credentials via the nested transactions/
    line_items structure, reports the outcome, and logs the transaction.
    On decline, marks needs_attention rather than retrying."""
    result = prava.get_payment_result(prava_session_id)
    line_item = result.awaiting_line_item()

    if line_item is None:
        fallback_ref = next(
            (li.txn_ref_id for txn in result.transactions for li in txn.line_items), None
        )
        if fallback_ref:
            prava.report_status(prava_session_id, fallback_ref, "DECLINED")
        item.status = "needs_attention"
        session.commit()
        raise PaymentDeclinedError(f"unexpected payment result status: {result.status}")

    prava.report_status(prava_session_id, line_item.txn_ref_id, "APPROVED")

    txn = Transaction(
        item_id=item.id, prava_txn_id=line_item.txn_ref_id, amount=item.amount, status="real",
        spend_limit_remaining=spend_limit - item.amount, created_at=datetime.utcnow(),
    )
    session.add(txn)
    item.status = "renewed" if item.type != "api_credits" else "topped_up"
    session.commit()
    return txn
