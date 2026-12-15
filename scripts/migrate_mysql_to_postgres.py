"""One-time, all-or-nothing copy of the six local MySQL tables to Neon.

Run Alembic first, stop application writes, and set MYSQL_SOURCE_URL plus
DATABASE_URL_UNPOOLED. The target must have no application rows. This script
never changes the source database or drops target tables.
"""

import os

from sqlalchemy import MetaData, create_engine, func, select, text
from sqlalchemy.pool import NullPool
from sqlmodel import SQLModel

import models  # noqa: F401 - register table metadata


def postgres_url(raw: str) -> str:
    if raw.startswith("postgres://"):
        return "postgresql+psycopg://" + raw[len("postgres://"):]
    if raw.startswith("postgresql://"):
        return "postgresql+psycopg://" + raw[len("postgresql://"):]
    if raw.startswith("postgresql+psycopg://"):
        return raw
    raise ValueError("DATABASE_URL_UNPOOLED must be a PostgreSQL URL.")


def main() -> None:
    source_url = os.environ["MYSQL_SOURCE_URL"]
    if not source_url.startswith("mysql+"):
        raise ValueError("MYSQL_SOURCE_URL must use a MySQL SQLAlchemy driver.")
    target_url = postgres_url(os.environ["DATABASE_URL_UNPOOLED"])
    source_engine = create_engine(source_url, pool_pre_ping=True, poolclass=NullPool)
    target_engine = create_engine(target_url, pool_pre_ping=True, poolclass=NullPool)
    source_metadata = MetaData()
    source_metadata.reflect(bind=source_engine, only=list(SQLModel.metadata.tables))
    tables = SQLModel.metadata.sorted_tables
    with source_engine.connect() as source, target_engine.begin() as target:
        for table in tables:
            if target.scalar(select(func.count()).select_from(table)):
                raise RuntimeError(f"Target table {table.name} is not empty; no rows were copied.")
        counts = {}
        for table in tables:
            rows = [dict(row) for row in source.execute(select(source_metadata.tables[table.name])).mappings()]
            if rows:
                target.execute(table.insert(), rows)
                maximum_id = max(row["id"] for row in rows)
                target.execute(text("SELECT setval(pg_get_serial_sequence(:table_name, 'id'), :maximum_id, true)"),
                               {"table_name": table.name, "maximum_id": maximum_id})
            counts[table.name] = len(rows)
        for table in tables:
            actual = target.scalar(select(func.count()).select_from(table))
            if actual != counts[table.name]:
                raise RuntimeError(f"Row count mismatch for {table.name}; target transaction will roll back.")
    source_engine.dispose()
    target_engine.dispose()
    print("Copied and verified row counts:", counts)


if __name__ == "__main__":
    main()
