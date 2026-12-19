"""seed accounts

Revision ID: 85b9c478e8e2
Revises: 374104113022
Create Date: 2026-12-18 23:00:43.577875

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "85b9c478e8e2"
down_revision: str | Sequence[str] | None = "374104113022"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# A lightweight copy of the table, frozen as it was at this revision. Migrations must
# not import the app's tables.py: that file keeps changing, this migration never does.
accounts = sa.table(
    "accounts",
    sa.column("account_id", sa.String),
    sa.column("holder_name", sa.String),
    sa.column("agent", sa.String),
    sa.column("active", sa.Boolean),
)

SEED_ACCOUNTS = [
    {"account_id": "111-222", "holder_name": "Alice", "agent": "BANKCA01", "active": True},
    {"account_id": "333-444", "holder_name": "Bob", "agent": "BANKCA02", "active": True},
    {"account_id": "555-666", "holder_name": "Carol", "agent": "BANKCA01", "active": True},
    {"account_id": "777-888", "holder_name": "Dave", "agent": "BANKCA03", "active": False},
]


def upgrade() -> None:
    """Add the accounts the simulated rail knows about."""
    op.bulk_insert(accounts, SEED_ACCOUNTS)


def downgrade() -> None:
    """Remove exactly the rows upgrade() added."""
    ids = [a["account_id"] for a in SEED_ACCOUNTS]
    op.execute(accounts.delete().where(accounts.c.account_id.in_(ids)))
