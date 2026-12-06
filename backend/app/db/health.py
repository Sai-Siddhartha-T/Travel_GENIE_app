"""Database health check."""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.db.engine import async_engine


async def check_database(engine: AsyncEngine | None = None) -> dict[str, object]:
    """Verify database availability and the migrated application schema.

    An engine can be supplied for diagnostics/tests; production callers use the
    application engine.
    """
    engine = engine or async_engine
    async with engine.connect() as connection:
        await connection.execute(text("SELECT 1"))
        # Readiness must fail if the application schema is missing or has not
        # been migrated, not merely when the PostgreSQL server is reachable.
        try:
            await connection.execute(text("SELECT 1 FROM trips LIMIT 1"))
            await connection.execute(text("SELECT 1 FROM workflow_runs LIMIT 1"))
            await connection.execute(text("SELECT 1 FROM workflow_registry LIMIT 1"))
            version = await connection.scalar(
                text("SELECT version_num FROM alembic_version")
            )
        except Exception as exc:  # noqa: BLE001 - normalize schema failures
            raise RuntimeError(
                "Database schema is missing or has not been migrated"
            ) from exc
        if not version:
            raise RuntimeError("Database has no applied Alembic migration")
    return {"database": "postgresql", "status": "ok"}
