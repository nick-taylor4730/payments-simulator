"""Shared test setup: point the app at the test database and reset it between tests."""

import os

# Must run before anything calls get_settings(), because settings are cached.
os.environ["PAYMENTS_DATABASE_URL"] = os.environ.get(
    "PAYMENTS_TEST_DATABASE_URL",
    "postgresql+psycopg://paysim:paysim-local-only@localhost:5432/paysim_test",
)

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from payments_api.db import get_engine  # noqa: E402
from payments_api.tables import Payment  # noqa: E402
from sqlalchemy import delete  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def migrated_database():
    """Run the real Alembic migrations once, so tests also prove the migrations work."""
    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture(autouse=True)
def clean_payments():
    """Each test starts with no payments (the seeded accounts stay)."""
    yield
    with Session(get_engine()) as session:
        session.execute(delete(Payment))
        session.commit()
