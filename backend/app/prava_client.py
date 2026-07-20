# backend/app/prava_client.py
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Protocol
import httpx


@dataclass
class PravaSession:
    session_id: str
    session_token: str
    iframe_url: str
    order_id: str
    expires_at: str


@dataclass
class LineItem:
    txn_ref_id: str
    total_amount: str
    status: str
    merchant_name: str | None = None
    merchant_url: str | None = None
    token: str | None = None
    dynamic_cvv: str | None = None
    expiry_month: str | None = None
    expiry_year: str | None = None


@dataclass
class Transaction:
    txn_id: str
    status: str
    line_items: list[LineItem] = field(default_factory=list)
    error: dict | None = None


@dataclass
class PravaPaymentResult:
    session_id: str
    status: str
    order_id: str | None = None
    transactions: list[Transaction] = field(default_factory=list)

    def awaiting_line_item(self) -> LineItem | None:
        """First line item with a usable card token, across all transactions."""
        for txn in self.transactions:
            for li in txn.line_items:
                if li.status == "awaiting_result" and li.token:
                    return li
        return None


class PravaClientProtocol(Protocol):
    def create_session(
        self, *, user_id: str, user_email: str, amount: float, currency: str,
        merchant_name: str, merchant_url: str, merchant_country: str,
        description: str, external_order_ref: str | None = None,
    ) -> PravaSession: ...
    def get_payment_result(self, session_id: str) -> PravaPaymentResult: ...
    def report_status(self, session_id: str, txn_ref_id: str, txn_status: str) -> dict: ...
    def revoke_session(self, session_id: str) -> None: ...


class PravaClient:
    """REST client for Prava's sandbox/live payments API. Schema verified
    directly against docs.prava.space/api-reference (Create Session, Get
    Payment Result, Report Status) — request/response shapes are nested
    (purchase_context, transactions[].line_items[]), not flat."""

    def __init__(self, secret_key: str, base_url: str = "https://sandbox.api.prava.space"):
        self._client = httpx.Client(base_url=base_url, headers={"Authorization": f"Bearer {secret_key}"}, timeout=15.0)

    def create_session(
        self, *, user_id: str, user_email: str, amount: float, currency: str,
        merchant_name: str, merchant_url: str, merchant_country: str,
        description: str, external_order_ref: str | None = None,
    ) -> PravaSession:
        body = {
            "user_id": user_id,
            "user_email": user_email,
            "total_amount": f"{amount:.2f}",
            "currency": currency,
            "purchase_context": [{
                "merchant_details": {
                    "name": merchant_name,
                    "url": merchant_url,
                    "country_code_iso2": merchant_country,
                },
                "product_details": [{
                    "description": description,
                    "unit_price": f"{amount:.2f}",
                }],
            }],
        }
        if external_order_ref:
            body["external_order_ref"] = external_order_ref

        response = self._client.post("/v1/sessions", json=body)
        response.raise_for_status()
        data = response.json()
        return PravaSession(
            session_id=data["session_id"],
            session_token=data["session_token"],
            iframe_url=data["iframe_url"],
            order_id=data["order_id"],
            expires_at=data["expires_at"],
        )

    def get_payment_result(self, session_id: str) -> PravaPaymentResult:
        response = self._client.get(f"/v1/sessions/{session_id}/payment-result")
        response.raise_for_status()
        data = response.json()

        transactions = [
            Transaction(
                txn_id=t["txn_id"],
                status=t["status"],
                line_items=[
                    LineItem(
                        txn_ref_id=li["txn_ref_id"],
                        total_amount=li.get("total_amount", ""),
                        status=li.get("status", ""),
                        merchant_name=li.get("merchant_name"),
                        merchant_url=li.get("merchant_url"),
                        token=li.get("token"),
                        dynamic_cvv=li.get("dynamic_cvv"),
                        expiry_month=li.get("expiry_month"),
                        expiry_year=li.get("expiry_year"),
                    )
                    for li in t.get("line_items", [])
                ],
                error=t.get("error"),
            )
            for t in data.get("transactions", [])
        ]
        return PravaPaymentResult(
            session_id=data["session_id"],
            status=data["status"],
            order_id=data.get("order_id"),
            transactions=transactions,
        )

    def report_status(self, session_id: str, txn_ref_id: str, txn_status: str) -> dict:
        response = self._client.post(
            f"/v1/sessions/{session_id}/report-status",
            json={"txn_ref_id": txn_ref_id, "txn_status": txn_status},
        )
        response.raise_for_status()
        return response.json()

    def revoke_session(self, session_id: str) -> None:
        response = self._client.post(f"/v1/sessions/{session_id}/revoke")
        response.raise_for_status()

    def close(self) -> None:
        self._client.close()
