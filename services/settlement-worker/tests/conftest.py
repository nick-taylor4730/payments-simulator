"""Test setup. The payments table belongs to payments-api, so we borrow its migrations."""

import os
import subprocess
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text

TEST_DB = os.environ.get(
    "SETTLEMENT_TEST_DATABASE_URL",
    "postgresql+psycopg://paysim:paysim-local-only@localhost:5432/paysim_test",
)
PAYMENTS_API = Path(__file__).parents[2] / "payments-api"

# A minimal payment row: only status matters to the worker.
INSERT_PAYMENT = text(
    "INSERT INTO payments (id, debtor_agent, msg_id, request_hash, end_to_end_id, amount,"
    " currency, debtor_account, creditor_account, status, status_msg_id)"
    " VALUES (gen_random_uuid(), 'BANKCA01', left(gen_random_uuid()::text, 35), 'test',"
    " 'E2E-TEST', 10.00, 'CAD', '111-222', '333-444', :status, 'PACS002-TEST')"
    " RETURNING id"
)


@pytest.fixture(scope="session")
def engine():
    """Bring paysim_test up to the API's latest schema, using the API's own Alembic."""
    subprocess.run(
        ["uv", "run", "alembic", "upgrade", "head"],
        cwd=PAYMENTS_API,
        env=os.environ | {"PAYMENTS_DATABASE_URL": TEST_DB},
        check=True,
    )
    engine = create_engine(TEST_DB)
    yield engine
    engine.dispose()


@pytest.fixture
def make_payment(engine):
    """Insert a payment row with the given status; returns its id. Cleans up after."""
    ids = []

    def _make(status: str):
        with engine.begin() as conn:
            payment_id = conn.execute(INSERT_PAYMENT, {"status": status}).scalar_one()
        ids.append(payment_id)
        return payment_id

    yield _make
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM payments WHERE id = ANY(:ids)"), {"ids": ids})
