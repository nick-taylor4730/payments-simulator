"""Business rules for one pacs.008: idempotency, account checks, limit check."""

import hashlib
import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from payments_api.config import Settings
from payments_api.messaging import Publisher
from payments_api.models import Pacs002, Pacs008, ReasonCode, TxStatus
from payments_api.tables import Account, Payment


def new_status_msg_id() -> str:
    return f"PACS002-{uuid.uuid4().hex[:20]}"


def fingerprint(payment: Pacs008) -> str:
    """SHA-256 of the message, so a retry can be told apart from a reused msg_id."""
    return hashlib.sha256(payment.model_dump_json().encode()).hexdigest()


def report_from_row(row: Payment) -> Pacs002:
    return Pacs002(
        msg_id=row.status_msg_id,
        creation_datetime=row.created_at,
        original_msg_id=row.msg_id,
        original_end_to_end_id=row.end_to_end_id,
        status=TxStatus(row.status),
        reason=ReasonCode(row.reason) if row.reason else None,
    )


def duplicate_report(payment: Pacs008) -> Pacs002:
    return Pacs002(
        msg_id=new_status_msg_id(),
        creation_datetime=datetime.now(UTC),
        original_msg_id=payment.msg_id,
        original_end_to_end_id=payment.end_to_end_id,
        status=TxStatus.RJCT,
        reason=ReasonCode.DUPL,
    )


def find_existing(session: Session, payment: Pacs008) -> Payment | None:
    """The earlier payment with this msg_id from the same sending bank, if any."""
    return session.scalar(
        select(Payment).where(
            Payment.debtor_agent == payment.debtor.agent,
            Payment.msg_id == payment.msg_id,
        )
    )


def account_is_open(session: Session, account_id: str) -> bool:
    account = session.get(Account, account_id)
    return account is not None and account.active


def decide(
    session: Session, payment: Pacs008, settings: Settings
) -> tuple[TxStatus, ReasonCode | None]:
    if not (
        account_is_open(session, payment.debtor.account)
        and account_is_open(session, payment.creditor.account)
    ):
        return TxStatus.RJCT, ReasonCode.AC01
    if payment.amount > settings.max_amount:
        return TxStatus.RJCT, ReasonCode.AM02
    return TxStatus.ACSP, None


def insert_payment(
    session: Session, payment: Pacs008, settings: Settings, request_hash: str
) -> Payment:
    """Decide and store a new payment. Returns the stored row."""
    status, reason = decide(session, payment, settings)
    row = Payment(
        debtor_agent=payment.debtor.agent,
        msg_id=payment.msg_id,
        request_hash=request_hash,
        end_to_end_id=payment.end_to_end_id,
        amount=payment.amount,
        currency=payment.currency,
        debtor_account=payment.debtor.account,
        creditor_account=payment.creditor.account,
        status=status,
        reason=reason,
        status_msg_id=new_status_msg_id(),
    )
    session.add(row)
    try:
        session.commit()
    except IntegrityError:
        # Two copies of the same message arrived at the same moment and the other one
        # won the race. The unique constraint stopped a double payment;
        # carry on with the winner's row as if we had seen it first.
        session.rollback()
        existing = find_existing(session, payment)
        if existing is None:
            raise  # a different constraint failed: a real error, so let it surface
        return existing
    session.refresh(row)
    return row


def process_payment(
    session: Session, payment: Pacs008, settings: Settings, publisher: Publisher
) -> Pacs002:
    request_hash = fingerprint(payment)

    row = find_existing(session, payment)
    if row is None:
        row = insert_payment(session, payment, settings, request_hash)
    elif row.request_hash != request_hash:
        return duplicate_report(payment)  # same msg_id, different content

    # Accepted but not settled yet: (re)send it to settlement. On a retry this resends,
    # which heals a publish that failed the first time. Duplicate detection on the
    # queue and an idempotent worker make the extra copy harmless.
    if row.status == TxStatus.ACSP:
        publisher.publish(row)
    return report_from_row(row)
