import json
import uuid

from settlement_worker.settle import Outcome, handle, settle
from sqlalchemy import text


def body(payment_id) -> bytes:
    return json.dumps({"payment_id": str(payment_id)}).encode()


# ---- handle(): message parsing and outcomes, no database needed ----


def test_settles_a_payment():
    assert handle(body(uuid.uuid4()), lambda _id: True) is Outcome.SETTLED


def test_second_delivery_is_already_settled():
    assert handle(body(uuid.uuid4()), lambda _id: False) is Outcome.ALREADY_SETTLED


def test_unreadable_json_is_poison():
    assert handle(b"not json", lambda _id: True) is Outcome.POISON


def test_missing_or_bad_payment_id_is_poison():
    assert handle(b'{"amount": "10.00"}', lambda _id: True) is Outcome.POISON
    assert handle(b'{"payment_id": "abc"}', lambda _id: True) is Outcome.POISON


# ---- settle(): the real SQL against the test database ----


def status_of(engine, payment_id) -> str:
    with engine.connect() as conn:
        query = text("SELECT status FROM payments WHERE id = :id")
        return conn.execute(query, {"id": payment_id}).scalar_one()


def test_settle_moves_acsp_to_acsc(engine, make_payment):
    payment_id = make_payment("ACSP")
    assert settle(engine, payment_id) is True
    assert status_of(engine, payment_id) == "ACSC"


def test_settling_twice_changes_nothing(engine, make_payment):
    payment_id = make_payment("ACSP")
    settle(engine, payment_id)
    assert settle(engine, payment_id) is False


def test_rejected_payment_is_never_settled(engine, make_payment):
    payment_id = make_payment("RJCT")
    assert settle(engine, payment_id) is False
    assert status_of(engine, payment_id) == "RJCT"
