"""SQLAlchemy engine and session management."""

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import settings

_engine_options: dict = {
    "pool_pre_ping": True,
    "echo": settings.sql_echo,
}
if settings.environment == "test":
    # Connections must not leak between the separate event loops used by tests.
    _engine_options["poolclass"] = NullPool

async_engine: AsyncEngine = create_async_engine(settings.database_url, **_engine_options)

async_session_factory = async_sessionmaker(
    bind=async_engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

sync_engine: Engine = create_engine(settings.database_sync_url, **_engine_options)

sync_session_factory = sessionmaker(bind=sync_engine, class_=Session, expire_on_commit=False)
