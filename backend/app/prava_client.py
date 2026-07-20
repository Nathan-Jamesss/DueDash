# backend/app/prava_client.py
from __future__ import annotations
from dataclasses import dataclass
from typing import Protocol
import httpx


@dataclass
class PravaSession:
    session_id: str
    iframe_url: str
    status: str


@dataclass
class PravaPaymentResult:
    status: str
    token: str | None
    dynamic_cvv: str | None


class PravaClientProtocol(Protocol):
    def create_session(self, merchant: str, amount: float, order_ref: str) -> PravaSession: ...
    def get_payment_result(self, session_id: str) -> PravaPaymentResult: ...
    def report_status(self, session_id: str, outcome: str) -> None: ...
    def revoke_session(self, session_id: str) -> None: ...


class PravaClient:
    def __init__(self, secret_key: str, base_url: str = "https://sandbox.api.prava.space"):
        self._client = httpx.Client(base_url=base_url, headers={"Authorization": f"Bearer {secret_key}"}, timeout=15.0)

    def create_session(self, merchant: str, amount: float, order_ref: str) -> PravaSession:
        response = self._client.post("/v1/sessions", json={"merchant": merchant, "amount": amount, "order_ref": order_ref})
        response.raise_for_status()
        data = response.json()
        return PravaSession(session_id=data["session_id"], iframe_url=data["iframe_url"], status=data["status"])

    def get_payment_result(self, session_id: str) -> PravaPaymentResult:
        response = self._client.get(f"/v1/sessions/{session_id}/result")
        response.raise_for_status()
        data = response.json()
        return PravaPaymentResult(status=data["status"], token=data.get("token"), dynamic_cvv=data.get("dynamic_cvv"))

    def report_status(self, session_id: str, outcome: str) -> None:
        response = self._client.post(f"/v1/sessions/{session_id}/report-status", json={"status": outcome})
        response.raise_for_status()

    def revoke_session(self, session_id: str) -> None:
        response = self._client.post(f"/v1/sessions/{session_id}/revoke")
        response.raise_for_status()

    def close(self) -> None:
        self._client.close()
