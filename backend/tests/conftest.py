"""The tests run on the real PostgreSQL of compose, in a database of their own.

The database of the app is never touched: before any `app` module is
imported, DATABASE_URL is pointed at `techinsight_test`.
"""

import os

import pytest
import sqlalchemy
from sqlalchemy.engine import make_url

TEST_DATABASE = "techinsight_test"

_app_url = make_url(
    os.environ.get(
        "DATABASE_URL", "postgresql+psycopg://app:app@db:5432/techinsight"
    )
)
_test_url = _app_url.set(database=TEST_DATABASE)


def _create_test_database() -> None:
    # CREATE DATABASE cannot run inside a transaction.
    admin = sqlalchemy.create_engine(_app_url, isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        exists = conn.execute(
            sqlalchemy.text("SELECT 1 FROM pg_database WHERE datname = :name"),
            {"name": TEST_DATABASE},
        ).scalar()
        if not exists:
            conn.execute(sqlalchemy.text(f'CREATE DATABASE "{TEST_DATABASE}"'))
    admin.dispose()


_create_test_database()
os.environ["DATABASE_URL"] = _test_url.render_as_string(hide_password=False)

# From here on, every `app` module sees the test database.
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402

from app.db import engine  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def migrated_database() -> None:
    assert engine.url.database == TEST_DATABASE
    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture(autouse=True)
def empty_articles(migrated_database: None) -> None:
    """Every test starts with no articles and with the id sequence at its start."""
    assert engine.url.database == TEST_DATABASE
    with engine.begin() as conn:
        conn.execute(
            sqlalchemy.text("TRUNCATE articles RESTART IDENTITY CASCADE")
        )
