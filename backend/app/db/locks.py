"""PostgreSQL advisory locks for workflow-level single-flight execution."""

import hashlib
from contextlib import asynccontextmanager
from contextvars import ContextVar
from typing import AsyncIterator

from sqlalchemy import text

from app.db.engine import async_engine

_held_locks: ContextVar[frozenset[str]] = ContextVar(
    "held_postgres_locks", default=frozenset()
)


def _lock_id(name: str) -> int:
    digest = hashlib.sha256(name.encode("utf-8")).digest()[:8]
    return int.from_bytes(digest, byteorder="big", signed=True)


@asynccontextmanager
async def postgres_advisory_lock(name: str) -> AsyncIterator[None]:
    """Serialize work by key across application processes using PostgreSQL."""
    held = _held_locks.get()
    if name in held:
        # Workflow graph nodes reuse the lock already held by their caller.
        yield
        return

    connection = await async_engine.connect()
    token = None
    lock_id = _lock_id(name)
    lock_attempted = False
    try:
        await connection.execution_options(isolation_level="AUTOCOMMIT")
        lock_attempted = True
        await connection.scalar(
            text("SELECT pg_advisory_lock(:lock_id)"), {"lock_id": lock_id}
        )
        token = _held_locks.set(held | {name})
        try:
            yield
        finally:
            try:
                if lock_attempted:
                    await connection.scalar(
                        text("SELECT pg_advisory_unlock(:lock_id)"),
                        {"lock_id": lock_id},
                    )
            except BaseException:
                await connection.invalidate()
                raise
            finally:
                if token is not None:
                    _held_locks.reset(token)
    finally:
        await connection.close()
