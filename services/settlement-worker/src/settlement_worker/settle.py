"""What settling a payment means, kept apart from Service Bus so it is easy to test."""

import json
import uuid
from collections.abc import Callable
from enum import StrEnum

from sqlalchemy import Engine, text

# The WHERE clause is the idempotency check: only an ACSP payment can become ACSC.
# A second delivery of the same message matches no rows and changes nothing.
SETTLE_SQL = text(
    "UPDATE payments SET status = 'ACSC', settled_at = now() "
    "WHERE id = :payment_id AND status = 'ACSP'"
)


class Outcome(StrEnum):
    SETTLED = "settled"
    ALREADY_SETTLED = "already_settled"  # a duplicate delivery: fine, just complete it
    POISON = "poison"  # can never succeed, however often we retry: dead-letter it


def settle(engine: Engine, payment_id: uuid.UUID) -> bool:
    """Mark one payment settled. True if this call settled it, False if nothing to do."""
    with engine.begin() as conn:  # begin() commits on success, rolls back on error
        return conn.execute(SETTLE_SQL, {"payment_id": payment_id}).rowcount == 1


def handle(body: bytes, settle_payment: Callable[[uuid.UUID], bool]) -> Outcome:
    """Decide what to do with one message body. Database errors are not caught here:
    they are temporary, so the caller abandons the message and Service Bus redelivers it."""
    try:
        payment_id = uuid.UUID(str(json.loads(body)["payment_id"]))
    except (ValueError, KeyError, TypeError):
        return Outcome.POISON
    return Outcome.SETTLED if settle_payment(payment_id) else Outcome.ALREADY_SETTLED
