"""Message shapes: a simplified ISO 20022 pacs.008 in, a pacs.002 out."""

from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Party(BaseModel):
    """A debtor or creditor: who they are, their account, and their bank (agent)."""

    name: str = Field(min_length=1, max_length=140)
    account: str = Field(min_length=1, max_length=34)
    agent: str = Field(min_length=1, max_length=11)


class Pacs008(BaseModel):
    """Simplified FI-to-FI customer credit transfer."""

    model_config = ConfigDict(extra="forbid")

    msg_id: str = Field(min_length=1, max_length=35)
    creation_datetime: datetime
    end_to_end_id: str = Field(min_length=1, max_length=35)
    amount: Decimal = Field(gt=0, max_digits=18, decimal_places=2)
    currency: Literal["CAD"]
    debtor: Party
    creditor: Party
    remittance_info: str | None = Field(default=None, max_length=140)

class ErrorDetail(BaseModel):
    "Simplified error detail model for error responses."
    detail: str

class TxStatus(StrEnum):
    ACSP = "ACSP"  # accepted, settlement in process
    ACSC = "ACSC"  # accepted, settlement completed
    RJCT = "RJCT"  # rejected


class ReasonCode(StrEnum):
    FF01 = "FF01"  # invalid file format
    AM02 = "AM02"  # amount over the allowed maximum
    AC01 = "AC01"  # incorrect account number
    DUPL = "DUPL"  # duplicate message


class Pacs002(BaseModel):
    """Payment status report sent back to the participant."""

    msg_id: str
    creation_datetime: datetime
    original_msg_id: str | None
    original_end_to_end_id: str | None
    status: TxStatus
    reason: ReasonCode | None = None
