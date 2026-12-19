"""Database connection: one engine per process, one session per request."""

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

from payments_api.config import get_settings


@lru_cache
def get_engine() -> Engine:
    # pool_pre_ping checks a pooled connection is alive before using it, so a
    # database restart shows up as one slow request instead of a burst of errors.
    return create_engine(get_settings().database_url, pool_pre_ping=True)


def get_session() -> Iterator[Session]:
    with Session(get_engine()) as session:
        yield session
