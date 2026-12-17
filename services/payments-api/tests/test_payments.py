from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from payments_api.config import Settings, get_settings
from payments_api.main import app

client = TestClient(app)


@pytest.fixture
def pacs008() -> dict:
    """A valid payment. Each test changes only the field it cares about."""
    return {
        "msg_id": "MSG-0001",
        "creation_datetime": "2026-12-14T10:00:00Z",
        "end_to_end_id": "E2E-0001",
        "amount": "125.50",
        "currency": "CAD",
        "debtor": {"name": "Alice", "account": "111-222", "agent": "BANKCA01"},
        "creditor": {"name": "Bob", "account": "333-444", "agent": "BANKCA02"},
    }


def test_healthz():
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_valid_payment_is_accepted(pacs008):
    response = client.post("/payments", json=pacs008)
    assert response.status_code == 202
    body = response.json()
    assert body["status"] == "ACSP"
    assert body["reason"] is None
    assert body["original_msg_id"] == "MSG-0001"


def test_amount_over_limit_is_rejected_am02(pacs008):
    pacs008["amount"] = "10000.01"
    response = client.post("/payments", json=pacs008)
    assert response.status_code == 422
    assert response.json()["status"] == "RJCT"
    assert response.json()["reason"] == "AM02"


def test_amount_at_limit_is_accepted(pacs008):
    pacs008["amount"] = "10000.00"
    assert client.post("/payments", json=pacs008).json()["status"] == "ACSP"


@pytest.mark.parametrize(
    "field, bad_value",
    [
        ("currency", "USD"),
        ("amount", "-5.00"),
        ("amount", "1.234"),
        ("msg_id", ""),
        ("creation_datetime", "not-a-date"),
    ],
)
def test_malformed_message_is_rejected_ff01(pacs008, field, bad_value):
    pacs008[field] = bad_value
    response = client.post("/payments", json=pacs008)
    assert response.status_code == 400
    assert response.json()["status"] == "RJCT"
    assert response.json()["reason"] == "FF01"


def test_missing_field_is_rejected_ff01(pacs008):
    del pacs008["creditor"]
    response = client.post("/payments", json=pacs008)
    assert response.status_code == 400
    assert response.json()["reason"] == "FF01"


def test_limit_comes_from_settings(pacs008):
    app.dependency_overrides[get_settings] = lambda: Settings(max_amount=Decimal("100.00"))
    try:
        pacs008["amount"] = "100.01"
        assert client.post("/payments", json=pacs008).json()["reason"] == "AM02"
    finally:
        app.dependency_overrides.clear()
