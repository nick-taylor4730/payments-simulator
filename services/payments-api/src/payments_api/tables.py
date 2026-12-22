"""Database tables (SQLAlchemy). The API message shapes live in models.py."""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, Numeric, String, UniqueConstraint, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Account(Base):
    """Reference data: accounts the simulated rail knows about."""

    __tablename__ = "accounts"

    account_id: Mapped[str] = mapped_column(String(34), primary_key=True)
    holder_name: Mapped[str] = mapped_column(String(140))
    agent: Mapped[str] = mapped_column(String(11))
    active: Mapped[bool] = mapped_column(default=True)


class Payment(Base):
    """One row per pacs.008 we answered, accepted or rejected."""

    __tablename__ = "payments"
    # As in ISO 20022, a msg_id only has to be unique per sending bank (the debtor agent).
    __table_args__ = (UniqueConstraint("debtor_agent", "msg_id", name="uq_payments_sender_msg_id"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    debtor_agent: Mapped[str] = mapped_column(String(11))
    msg_id: Mapped[str] = mapped_column(String(35))
    request_hash: Mapped[str] = mapped_column(String(64))
    end_to_end_id: Mapped[str] = mapped_column(String(35), index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    currency: Mapped[str] = mapped_column(String(3))
    debtor_account: Mapped[str] = mapped_column(String(34))
    creditor_account: Mapped[str] = mapped_column(String(34))
    status: Mapped[str] = mapped_column(String(4))
    reason: Mapped[str | None] = mapped_column(String(4))
    status_msg_id: Mapped[str] = mapped_column(String(35))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    settled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
