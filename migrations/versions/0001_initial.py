"""Create the six application tables on a fresh Neon database.

Revision ID: 0001_initial
Revises:
"""

from alembic import op
from sqlalchemy import inspect
from sqlmodel import SQLModel

import models  # noqa: F401 - register SQLModel tables

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    connection = op.get_bind()
    existing = set(inspect(connection).get_table_names())
    application_tables = set(SQLModel.metadata.tables)
    if existing & application_tables:
        raise RuntimeError("Application tables already exist. Review them before stamping this migration.")
    SQLModel.metadata.create_all(bind=connection)


def downgrade() -> None:
    raise RuntimeError("The initial migration cannot be downgraded because that would delete store data.")
