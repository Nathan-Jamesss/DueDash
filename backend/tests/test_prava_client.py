# backend/tests/test_prava_client.py
import json
import respx
import httpx
from app.prava_client import PravaClient


@respx.mock
def test_create_session_returns_parsed_session_and_sends_nested_purchase_context():
    route = respx.post("https://sandbox.api.prava.space/v1/sessions").mock(
        return_value=httpx.Response(201, json={
            "session_id": "sess_abc123",
            "session_token": "jwt_token_xyz",
            "iframe_url": "https://sandbox.collect.prava.space/sess_abc123",
            "order_id": "order_789",
            "expires_at": "2026-07-20T12:00:00Z",
        })
    )
    client = PravaClient(secret_key="sk_test_xxx")

    session = client.create_session(
        user_id="duedash-demo-user",
        user_email="demo@duedash.app",
        amount=12.98,
        currency="USD",
        merchant_name="Namecheap (demo)",
        merchant_url="https://namecheap-demo.example",
        merchant_country="US",
        description="Domain renewal",
        external_order_ref="item-42",
    )

    assert session.session_id == "sess_abc123"
    assert session.session_token == "jwt_token_xyz"
    assert session.order_id == "order_789"

    sent_body = json.loads(route.calls.last.request.content)
    assert sent_body["user_id"] == "duedash-demo-user"
    assert sent_body["total_amount"] == "12.98"
    assert sent_body["currency"] == "USD"
    assert sent_body["purchase_context"] == [{
        "merchant_details": {"name": "Namecheap (demo)", "url": "https://namecheap-demo.example", "country_code_iso2": "US"},
        "product_details": [{"description": "Domain renewal", "unit_price": "12.98"}],
    }]
    assert sent_body["external_order_ref"] == "item-42"


@respx.mock
def test_get_payment_result_parses_nested_transactions_and_line_items():
    respx.get("https://sandbox.api.prava.space/v1/sessions/sess_abc123/payment-result").mock(
        return_value=httpx.Response(200, json={
            "session_id": "sess_abc123",
            "order_id": "order_789",
            "status": "awaiting_result",
            "transactions": [{
                "txn_id": "txn_1",
                "status": "awaiting_result",
                "line_items": [{
                    "txn_ref_id": "li_ref_1",
                    "merchant_name": "Namecheap (demo)",
                    "merchant_url": "https://namecheap-demo.example",
                    "total_amount": "12.98",
                    "status": "awaiting_result",
                    "token": "4111111111111111",
                    "dynamic_cvv": "123",
                    "expiry_month": "12",
                    "expiry_year": "27",
                }],
            }],
        })
    )
    client = PravaClient(secret_key="sk_test_xxx")

    result = client.get_payment_result("sess_abc123")

    assert result.status == "awaiting_result"
    assert len(result.transactions) == 1
    line_item = result.transactions[0].line_items[0]
    assert line_item.txn_ref_id == "li_ref_1"
    assert line_item.token == "4111111111111111"
    assert line_item.dynamic_cvv == "123"

    awaiting = result.awaiting_line_item()
    assert awaiting is not None
    assert awaiting.txn_ref_id == "li_ref_1"


@respx.mock
def test_report_status_posts_txn_ref_id_and_txn_status():
    route = respx.post("https://sandbox.api.prava.space/v1/sessions/sess_abc123/report-status").mock(
        return_value=httpx.Response(200, json={
            "status": "confirmed", "txn_ref_id": "li_ref_1", "txn_status": "APPROVED", "visa_confirmation": "SUCCESS",
        })
    )
    client = PravaClient(secret_key="sk_test_xxx")

    result = client.report_status("sess_abc123", "li_ref_1", "APPROVED")

    assert route.called
    sent_body = json.loads(route.calls.last.request.content)
    assert sent_body == {"txn_ref_id": "li_ref_1", "txn_status": "APPROVED"}
    assert result["txn_status"] == "APPROVED"
