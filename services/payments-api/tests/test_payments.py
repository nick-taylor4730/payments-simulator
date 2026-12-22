from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from payments_api.config import Settings, get_settings
from payments_api.db import get_engine
from payments_api.main import app
from payments_api.tables import Payment
from sqlalchemy import select
from sqlalchemy.orm import Session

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


def test_unknown_account_is_rejected_ac01(pacs008):
    pacs008["creditor"]["account"] = "999-999"
    response = client.post("/payments", json=pacs008)
    assert response.status_code == 422
    assert response.json()["reason"] == "AC01"


def test_closed_account_is_rejected_ac01(pacs008):
    pacs008["debtor"]["account"] = "777-888"  # Dave's account is closed in the seed data
    assert client.post("/payments", json=pacs008).json()["reason"] == "AC01"


def test_retry_gets_the_same_answer(pacs008):
    first = client.post("/payments", json=pacs008)
    retry = client.post("/payments", json=pacs008)
    assert retry.status_code == first.status_code == 202
    assert retry.json() == first.json()  # same pacs.002, same msg_id, nothing new created


def test_reused_msg_id_with_different_content_is_rejected_dupl(pacs008):
    client.post("/payments", json=pacs008)
    pacs008["amount"] = "999.00"
    response = client.post("/payments", json=pacs008)
    assert response.status_code == 422
    assert response.json()["reason"] == "DUPL"


def test_payment_is_stored_once(pacs008):
    client.post("/payments", json=pacs008)
    client.post("/payments", json=pacs008)
    with Session(get_engine()) as session:
        rows = session.scalars(select(Payment).where(Payment.msg_id == "MSG-0001")).all()
    assert len(rows) == 1
    assert rows[0].status == "ACSP"
    assert rows[0].amount == Decimal("125.50")


def test_same_msg_id_from_a_different_bank_is_a_new_payment(pacs008):
    client.post("/payments", json=pacs008)
    pacs008["debtor"] = {"name": "Carol", "account": "555-666", "agent": "BANKCA03"}
    response = client.post("/payments", json=pacs008)
    assert response.status_code == 202
    assert response.json()["status"] == "ACSP"

def test_accepted_payment_is_sent_to_settlement(pacs008, publisher):
    client.post("/payments", json=pacs008)
    assert len(publisher.published) == 1
    assert publisher.published[0].end_to_end_id == "E2E-0001"


def test_rejected_payment_is_not_sent_to_settlement(pacs008, publisher):
    pacs008["amount"] = "10000.01"
    client.post("/payments", json=pacs008)
    assert publisher.published == []


def test_retry_sends_the_same_payment_again(pacs008, publisher):
    client.post("/payments", json=pacs008)
    client.post("/payments", json=pacs008)
    first, second = publisher.published
    assert first.id == second.id  # same payment id, so Service Bus drops the copy


def test_queue_down_returns_503_and_a_retry_recovers(pacs008, publisher):
    publisher.fail = True
    response = client.post("/payments", json=pacs008)
    assert response.status_code == 503
    assert response.headers["Retry-After"] == "5"

    publisher.fail = False
    retry = client.post("/payments", json=pacs008)
    assert retry.status_code == 202
    assert len(publisher.published) == 1


def test_retry_after_settlement_is_still_202(pacs008):
    client.post("/payments", json=pacs008)
    with Session(get_engine()) as session:  # pretend the settlement-worker ran
        payment = session.scalars(select(Payment)).one()
        payment.status = "ACSC"
        session.commit()

    retry = client.post("/payments", json=pacs008)
    assert retry.status_code == 202
    assert retry.json()["status"] == "ACSC"
