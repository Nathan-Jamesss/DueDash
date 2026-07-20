# backend/tests/test_prava_client.py
import json
import respx
import httpx
from app.prava_client import PravaClient


@respx.mock
def test_create_session_returns_parsed_session():
    respx.post("https://sandbox.api.prava.space/v1/sessions").mock(
        return_value=httpx.Response(200, json={
            "session_id": "sess_abc123",
            "iframe_url": "https://sandbox.collect.prava.space/sess_abc123",
            "status": "created",
        })
    )
    client = PravaClient(secret_key="sk_test_xxx")

    session = client.create_session(merchant="Namecheap (demo)", amount=12.98, order_ref="item-42")

    assert session.session_id == "sess_abc123"
    assert session.status == "created"


@respx.mock
def test_get_payment_result_returns_credentials_when_awaiting_result():
    respx.get("https://sandbox.api.prava.space/v1/sessions/sess_abc123/result").mock(
        return_value=httpx.Response(200, json={"status": "awaiting_result", "token": "tok_xyz", "dynamic_cvv": "123"})
    )
    client = PravaClient(secret_key="sk_test_xxx")

    result = client.get_payment_result("sess_abc123")

    assert result.status == "awaiting_result"
    assert result.token == "tok_xyz"


@respx.mock
def test_report_status_posts_outcome():
    route = respx.post("https://sandbox.api.prava.space/v1/sessions/sess_abc123/report-status").mock(
        return_value=httpx.Response(200, json={})
    )
    client = PravaClient(secret_key="sk_test_xxx")

    client.report_status("sess_abc123", "APPROVED")

    assert route.called
    sent_body = json.loads(route.calls.last.request.content)
    assert sent_body == {"status": "APPROVED"}
