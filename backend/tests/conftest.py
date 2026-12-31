"""Pytest configuration for Travel-Genie backend tests.

Tests run against a real PostgreSQL instance (never SQLite). The test database
is prepared by running the Alembic migrations, so migrations are exercised by
the test suite as well.
"""

import asyncio
import os
import sys
from pathlib import Path

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

BACKEND_DIR = Path(__file__).resolve().parents[1]
TEST_DATABASE_URL = "postgresql+psycopg://postgres@127.0.0.1:5432/travel_genie_test"
TEST_CHECKPOINT_URL = "postgresql://postgres@127.0.0.1:5432/travel_genie_test"

# Must be set before any application module imports Settings().
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["DATABASE_SYNC_URL"] = TEST_DATABASE_URL
os.environ["DATABASE_TEST_URL"] = TEST_DATABASE_URL
os.environ["DATABASE_TEST_SYNC_URL"] = TEST_DATABASE_URL
os.environ["CHECKPOINT_DATABASE_URL"] = TEST_CHECKPOINT_URL
os.environ["ATTRACTION_PROVIDER"] = "mock"
os.environ["ROUTES_PROVIDER"] = "mock"
os.environ["LLM_PROVIDER"] = "mock"
os.environ["ENVIRONMENT"] = "test"
os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def migrated_database() -> None:
    """Recreate the public schema and apply all Alembic migrations."""
    engine = create_engine(TEST_DATABASE_URL, isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as connection:
            connection.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
            connection.execute(text("CREATE SCHEMA public"))
    finally:
        engine.dispose()

    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    config.set_main_option("sqlalchemy.url", TEST_DATABASE_URL)
    command.upgrade(config, "head")


@pytest.fixture()
def db_engine():
    """Provide a synchronous engine bound to the test database."""
    engine = create_engine(TEST_DATABASE_URL, pool_pre_ping=True)
    yield engine
    engine.dispose()


@pytest.fixture(autouse=True)
def clean_tables(migrated_database):
    """Truncate application and checkpoint tables after each test."""
    yield
    engine = create_engine(TEST_DATABASE_URL, isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as connection:
            tables = connection.execute(
                text(
                    "SELECT tablename FROM pg_tables "
                    "WHERE schemaname = 'public' "
                    "AND tablename NOT IN ("
                    "'alembic_version', 'catalog_hotels', 'catalog_food_cafes', 'catalog_travel_modes'"
                    ")"
                )
            ).scalars().all()
            if tables:
                quoted = ", ".join(f'"{table}"' for table in tables)
                connection.execute(text(f"TRUNCATE TABLE {quoted} CASCADE"))
    finally:
        engine.dispose()
