"""Lightweight async SSE broadcaster for real-time Trip & Replanning updates.

Reuses FastAPI Server-Sent Events (consistent with /api/chitragupt/command/stream)
so no separate Socket.IO broker is needed.
"""

from __future__ import annotations

import asyncio
from collections import defaultdict
from datetime import datetime, timezone
import json
from typing import Any, AsyncIterator
from uuid import UUID, uuid4

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import redact_pii_recursive
from app.db.models.trip_domain_event import TripDomainEvent

_SUBSCRIBERS: dict[str, set[asyncio.Queue[str]]] = defaultdict(set)


def publish_trip_event(trip_id: UUID | str, event_type: str, payload: dict[str, Any] | None = None) -> None:
    """Broadcast a structured event to every live SSE listener watching trip_id."""
    key = str(trip_id)
    listeners = list(_SUBSCRIBERS.get(key) or ())
    if not listeners:
        return
    envelope = {
        "event": event_type,
        "trip_id": key,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "data": payload or {},
    }
    encoded = f"event: {event_type}\ndata: {json.dumps(envelope, default=str)}\n\n"
    for q in listeners:
        try:
            q.put_nowait(encoded)
        except asyncio.QueueFull:
            pass


async def subscribe_trip_events(trip_id: UUID | str, *, heartbeat_seconds: float = 15.0) -> AsyncIterator[str]:
    """Yield SSE frames for trip_id with periodic keep-alive comments."""
    key = str(trip_id)
    q: asyncio.Queue[str] = asyncio.Queue(maxsize=64)
    _SUBSCRIBERS[key].add(q)
    try:
        ready = json.dumps({"event": "connected", "trip_id": key, "timestamp": datetime.now(timezone.utc).isoformat()})
        yield f"event: connected\ndata: {ready}\n\n"
        while True:
            try:
                msg = await asyncio.wait_for(q.get(), timeout=heartbeat_seconds)
                yield msg
            except asyncio.TimeoutError:
                yield ": keepalive\n\n"
    finally:
        bucket = _SUBSCRIBERS.get(key)
        if bucket is not None:
            bucket.discard(q)
            if not bucket:
                _SUBSCRIBERS.pop(key, None)


async def append_domain_event(
    session: AsyncSession,
    *,
    trip_id: UUID,
    event_type: str,
    actor: str = "system",
    payload: dict[str, Any] | None = None,
    idempotency_key: str | None = None,
    notify: bool = True,
) -> dict[str, Any]:
    """Persist a durable PII-redacted domain event and emit PG NOTIFY + local SSE."""
    safe_payload = redact_pii_recursive(payload or {})
    if not isinstance(safe_payload, dict):
        safe_payload = {}
    now = datetime.now(timezone.utc)
    event_id = uuid4()

    stmt = (
        pg_insert(TripDomainEvent)
        .values(
            id=event_id,
            trip_id=trip_id,
            event_type=event_type[:80],
            actor=actor[:120],
            idempotency_key=idempotency_key,
            payload_json=safe_payload,
            created_at=now,
        )
        .on_conflict_do_nothing(index_elements=["idempotency_key"])
        .returning(TripDomainEvent.id)
    )
    inserted_id = (await session.execute(stmt)).scalar_one_or_none()
    if inserted_id is None and idempotency_key:
        existing = await session.scalar(
            select(TripDomainEvent).where(TripDomainEvent.idempotency_key == idempotency_key)
        )
        if existing is not None:
            return {
                "id": str(existing.id),
                "trip_id": str(existing.trip_id),
                "event_type": existing.event_type,
                "actor": existing.actor,
                "idempotency_key": existing.idempotency_key,
                "payload": existing.payload_json,
                "created_at": existing.created_at.isoformat(),
                "idempotent_replay": True,
            }

    record = {
        "id": str(inserted_id or event_id),
        "trip_id": str(trip_id),
        "event_type": event_type,
        "actor": actor,
        "idempotency_key": idempotency_key,
        "payload": safe_payload,
        "created_at": now.isoformat(),
        "idempotent_replay": False,
    }
    if notify:
        try:
            await session.execute(
                text("SELECT pg_notify('trip_events', :msg)"),
                {"msg": json.dumps({"trip_id": str(trip_id), "event_type": event_type, "id": record["id"]})},
            )
        except Exception:
            pass
        publish_trip_event(trip_id, event_type, safe_payload)
    return record


async def list_trip_domain_events(
    session: AsyncSession,
    trip_id: UUID,
    *,
    limit: int = 100,
) -> list[dict[str, Any]]:
    capped = max(1, min(limit, 500))
    rows = (
        await session.execute(
            select(TripDomainEvent)
            .where(TripDomainEvent.trip_id == trip_id)
            .order_by(TripDomainEvent.created_at.desc())
            .limit(capped)
        )
    ).scalars().all()
    return [
        {
            "id": str(row.id),
            "trip_id": str(row.trip_id),
            "event_type": row.event_type,
            "actor": row.actor,
            "idempotency_key": row.idempotency_key,
            "payload": row.payload_json,
            "created_at": row.created_at.isoformat(),
        }
        for row in rows
    ]
