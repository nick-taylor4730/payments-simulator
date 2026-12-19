"""payments-api: validates a pacs.008 and answers with a pacs.002."""

import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from sqlalchemy.orm import Session

from payments_api.config import Settings, get_settings
from payments_api.db import get_session
from payments_api.models import Pacs002, Pacs008, ReasonCode, TxStatus
from payments_api.payments import process_payment

app = FastAPI(title="payments-api")


def status_report(
    status: TxStatus,
    original: Pacs008 | None = None,
    reason: ReasonCode | None = None,
) -> Pacs002:
    return Pacs002(
        msg_id=f"PACS002-{uuid.uuid4().hex[:20]}",
        creation_datetime=datetime.now(UTC),
        original_msg_id=original.msg_id if original else None,
        original_end_to_end_id=original.end_to_end_id if original else None,
        status=status,
        reason=reason,
    )


@app.exception_handler(RequestValidationError)
async def malformed_message(request: Request, exc: RequestValidationError) -> JSONResponse:
    """A malformed pacs.008 still gets a pacs.002 back: RJCT with reason FF01."""
    report = status_report(TxStatus.RJCT, reason=ReasonCode.FF01)
    body = report.model_dump(mode="json") | {"errors": jsonable_errors(exc)}
    return JSONResponse(status_code=status.HTTP_400_BAD_REQUEST, content=body)


def jsonable_errors(exc: RequestValidationError) -> list[dict]:
    return [{"loc": list(e["loc"]), "msg": e["msg"]} for e in exc.errors()]


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@app.post(
    "/payments",
    response_model=Pacs002,
    status_code=status.HTTP_202_ACCEPTED,
    responses={
        422: {"model": Pacs002, "description": "Business reject: RJCT AM02, AC01 or DUPL"},
        400: {"model": Pacs002, "description": "Malformed pacs.008: RJCT FF01"},
    },
)
def submit_payment(
    payment: Pacs008,
    response: Response,
    settings: Annotated[Settings, Depends(get_settings)],
    session: Annotated[Session, Depends(get_session)],
) -> Pacs002:
    report = process_payment(session, payment, settings)
    if report.status == TxStatus.ACSP:
        response.status_code = status.HTTP_202_ACCEPTED
    else:
        response.status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    return report
