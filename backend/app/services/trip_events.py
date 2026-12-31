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
from uuid import UUID

_SUBSCRIBERS: dict[str, set[asyncio.Queue[str]]] = defaultdict(set)


async def publish_trip_event(trip_id: UUID | str, event_type: str, payload: dict[str, Any] | None = None) -> None:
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
