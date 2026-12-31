"""Chitragupt Persistent Memory Backend: semantic recall, behaviors & past bookings."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import math
import re
from typing import Any
from uuid import UUID, uuid4

import psycopg
from psycopg.rows import dict_row
from sqlalchemy import desc, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.models.booking import BookingAuthorization, BookingProposal, BookingRecord
from app.db.models.chitragupt_memory import ChitraguptBehaviorEvent, ChitraguptUserMemory
from app.db.models.trip import Trip


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def compute_semantic_embedding(text: str, dim: int = 24) -> list[float]:
    """Deterministic normalized token-hash embedding for fast, dependency-free cosine recall."""
    vec = [0.0] * dim
    tokens = re.findall(r"[a-z0-9₹]+", (text or "").lower())
    if not tokens:
        return vec
    for tok in tokens:
        h = hashlib.sha256(tok.encode("utf-8")).digest()
        idx = h[0] % dim
        sign = 1.0 if (h[1] % 2 == 0) else -1.0
        vec[idx] += sign * (1.0 + (h[2] / 255.0) * 0.5)
    norm = math.sqrt(sum(x * x for x in vec)) or 1.0
    return [round(x / norm, 6) for x in vec]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)


async def upsert_user_memory(
    session: AsyncSession,
    *,
    profile_id: str,
    memory_type: str,
    memory_key: str,
    content: str,
    source: str = "text",
    trip_id: UUID | None = None,
    confidence: float = 0.9,
) -> ChitraguptUserMemory:
    if not profile_id or not profile_id.strip():
        raise ValueError("profile_id is required for isolated user memory storage")
    clean_profile = profile_id.strip()[:120]
    clean_key = re.sub(r"[^a-z0-9_:-]+", "_", memory_key.strip().lower())[:120] or f"mem_{uuid4().hex[:8]}"
    clean_content = content.strip()[:800]
    emb = compute_semantic_embedding(f"{memory_type} {clean_key} {clean_content}")
    now = _utcnow()
    stmt = (
        pg_insert(ChitraguptUserMemory)
        .values(
            id=uuid4(),
            profile_id=clean_profile,
            trip_id=trip_id,
            memory_type=memory_type,
            memory_key=clean_key,
            content=clean_content,
            confidence=confidence,
            embedding_vec=emb,
            source=source,
            created_at=now,
            updated_at=now,
        )
        .on_conflict_do_update(
            constraint="uq_cg_memories_profile_key",
            set_={
                "content": clean_content,
                "memory_type": memory_type,
                "confidence": confidence,
                "embedding_vec": emb,
                "source": source,
                "trip_id": trip_id,
                "updated_at": now,
            },
        )
        .returning(ChitraguptUserMemory)
    )
    row = await session.scalar(stmt)
    await session.flush()
    assert row is not None
    return row


async def recall_relevant_memories(
    session: AsyncSession,
    *,
    profile_id: str,
    query: str = "",
    limit: int = 8,
) -> list[dict[str, Any]]:
    if not profile_id or not profile_id.strip():
        return []
    rows = (
        await session.scalars(
            select(ChitraguptUserMemory)
            .where(ChitraguptUserMemory.profile_id == profile_id.strip())
            .order_by(desc(ChitraguptUserMemory.updated_at))
            .limit(60)
        )
    ).all()
    if not rows:
        return []
    q_emb = compute_semantic_embedding(query)
    q_tokens = set(re.findall(r"[a-z0-9]+", (query or "").lower()))

    scored: list[tuple[float, ChitraguptUserMemory]] = []
    for r in rows:
        sim = cosine_similarity(q_emb, list(r.embedding_vec or [])) if q_tokens else 0.3
        r_tokens = set(re.findall(r"[a-z0-9]+", f"{r.memory_key} {r.content} {r.memory_type}".lower()))
        overlap = len(q_tokens & r_tokens) / max(1, len(q_tokens)) if q_tokens else 0.0
        score = sim * 0.55 + overlap * 0.35 + (float(r.confidence) * 0.1)
        scored.append((score, r))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [
        {
            "id": str(r.id),
            "memory_type": r.memory_type,
            "memory_key": r.memory_key,
            "content": r.content,
            "confidence": r.confidence,
            "score": round(score, 3),
            "source": r.source,
            "updated_at": r.updated_at.isoformat(),
        }
        for score, r in scored[:limit]
    ]


async def delete_user_memory(
    session: AsyncSession,
    *,
    memory_id: UUID,
    profile_id: str,
) -> bool:
    if not profile_id or not profile_id.strip():
        return False
    row = await session.get(ChitraguptUserMemory, memory_id)
    if row is None or row.profile_id != profile_id.strip():
        return False
    await session.delete(row)
    await session.flush()
    return True


async def record_behavior_event(
    session: AsyncSession,
    *,
    event_type: str,
    profile_id: str,
    session_id: UUID | None = None,
    trip_id: UUID | None = None,
    emotion_label: str | None = None,
    urgency_level: str | None = None,
    payload: dict[str, Any] | None = None,
) -> None:
    if not profile_id or not profile_id.strip():
        raise ValueError("profile_id is required for isolated behavior events")
    ev = ChitraguptBehaviorEvent(
        id=uuid4(),
        profile_id=profile_id.strip()[:120],
        session_id=session_id,
        trip_id=trip_id,
        event_type=event_type,
        emotion_label=emotion_label,
        urgency_level=urgency_level,
        payload_json=payload or {},
        created_at=_utcnow(),
    )
    session.add(ev)
    await session.flush()


async def extract_and_store_memories_from_text(
    session: AsyncSession,
    *,
    text: str,
    profile_id: str,
    trip_id: UUID | None = None,
    source: str = "text",
) -> list[str]:
    """Automatically extract durable user travel preferences & habits from natural text."""
    lower = (text or "").lower()
    saved_keys: list[str] = []

    rules: list[tuple[str, str, str, str]] = [
        ("vegetarian", "food_habit", "diet_vegetarian", "User prefers vegetarian food and restaurants."),
        ("vegan", "food_habit", "diet_vegan", "User prefers vegan food options."),
        ("jain meal", "food_habit", "diet_jain", "User prefers Jain meals."),
        ("window seat", "transport_habit", "seat_window", "User prefers window seats on flights/trains."),
        ("aisle seat", "transport_habit", "seat_aisle", "User prefers aisle seats."),
        ("lower berth", "transport_habit", "berth_lower", "User prefers lower berths on trains."),
        ("hate overnight bus", "dislike", "avoid_overnight_bus", "User dislikes overnight buses."),
        ("no overnight bus", "dislike", "avoid_overnight_bus", "User dislikes overnight buses."),
        ("avoid bus", "dislike", "avoid_bus", "User prefers to avoid buses when possible."),
        ("heritage cafe", "food_habit", "loves_heritage_cafes", "User enjoys heritage cafes and iconic local eateries."),
        ("luxury hotel", "hotel_habit", "hotel_tier_luxury", "User prefers luxury hotels."),
        ("budget hotel", "hotel_habit", "hotel_tier_budget", "User prefers budget-friendly hotels."),
        ("direct flight", "transport_habit", "prefers_direct_flight", "User prefers non-stop direct flights."),
        ("non-stop", "transport_habit", "prefers_direct_flight", "User prefers non-stop direct flights."),
    ]
    for phrase, mtype, mkey, content in rules:
        if phrase in lower:
            await upsert_user_memory(
                session,
                profile_id=profile_id,
                memory_type=mtype,
                memory_key=mkey,
                content=content,
                source=source,
                trip_id=trip_id,
            )
            saved_keys.append(mkey)

    hotel_cap_m = re.search(r"hotel[s]?\s+(?:under|below|max|within)\s*₹?\s*([\d,]+)", lower)
    if hotel_cap_m:
        amt = int(hotel_cap_m.group(1).replace(",", ""))
        if 500 <= amt <= 100000:
            await upsert_user_memory(
                session,
                profile_id=profile_id,
                memory_type="budget_habit",
                memory_key="preferred_hotel_cap_inr",
                content=f"User likes keeping hotel stays under ₹{amt:,}.",
                source=source,
                trip_id=trip_id,
            )
            saved_keys.append("preferred_hotel_cap_inr")

    rem_m = re.search(r"remember\s+(?:that\s+)?(.{4,180})", text, flags=re.IGNORECASE)
    if rem_m:
        fact = rem_m.group(1).strip().rstrip(".")
        digest = hashlib.sha256(fact.lower().encode("utf-8")).hexdigest()[:8]
        await upsert_user_memory(
            session,
            profile_id=profile_id,
            memory_type="preference",
            memory_key=f"explicit_{digest}",
            content=f"User explicitly asked to remember: {fact}",
            source=source,
            trip_id=trip_id,
            confidence=1.0,
        )
        saved_keys.append(f"explicit_{digest}")

    return saved_keys


def _fetch_catalog_bookings_sync(
    *,
    trip_ids: list[str],
    limit: int = 10,
) -> list[dict[str, Any]]:
    """Read issued tickets & passenger forms strictly scoped to authorized trip_ids."""
    if not trip_ids:
        return []
    secret_url = settings.catalog_database_url
    raw_url = secret_url.get_secret_value().strip() if secret_url else ""
    if not raw_url:
        return []
    dsn = raw_url.replace("postgresql+psycopg://", "postgresql://")
    try:
        with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=3) as conn:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT f.trip_id, f.travel_mode_type, f.provider_name, f.service_code,
                       f.hotel_name, f.nights, f.total_amount_inr, f.status,
                       t.travel_pnr, t.hotel_confirmation_code, t.payment_status,
                       t.razorpay_payment_id, t.created_at
                FROM booking_passenger_forms f
                LEFT JOIN booking_tickets t ON t.form_id = f.id
                WHERE f.trip_id::text = ANY(%s)
                ORDER BY f.updated_at DESC
                LIMIT %s
                """,
                (trip_ids, limit),
            )
            rows = cur.fetchall()
            return [
                {
                    "trip_id": str(r["trip_id"]),
                    "travel_mode": r["travel_mode_type"],
                    "provider": r["provider_name"],
                    "service_code": r["service_code"],
                    "hotel_name": r["hotel_name"],
                    "nights": r["nights"],
                    "total_amount_inr": r["total_amount_inr"],
                    "status": r["status"],
                    "travel_pnr": r.get("travel_pnr"),
                    "hotel_confirmation_code": r.get("hotel_confirmation_code"),
                    "payment_status": r.get("payment_status"),
                    "razorpay_payment_id": r.get("razorpay_payment_id"),
                }
                for r in rows
            ]
    except Exception:
        return []


async def get_past_bookings_context(
    session: AsyncSession,
    *,
    profile_id: str,
    authorized_trip_ids: list[UUID] | None = None,
    limit: int = 10,
) -> dict[str, Any]:
    """Aggregate past trips, booking proposals/records & catalog tickets strictly scoped to owner profile."""
    if not profile_id or not profile_id.strip():
        return {"past_trips": [], "booking_proposals": [], "confirmed_records": [], "catalog_tickets": []}
    clean_profile = profile_id.strip()
    if authorized_trip_ids:
        trip_filter = (Trip.owner_profile_id == clean_profile) | (Trip.id.in_(authorized_trip_ids))
    else:
        trip_filter = Trip.owner_profile_id == clean_profile
    past_trips = (
        await session.scalars(select(Trip).where(trip_filter).order_by(desc(Trip.created_at)).limit(limit))
    ).all()
    owned_ids = [t.id for t in past_trips]
    if not owned_ids:
        return {"past_trips": [], "booking_proposals": [], "confirmed_records": [], "catalog_tickets": []}

    proposals = (
        await session.scalars(
            select(BookingProposal)
            .where(BookingProposal.trip_id.in_(owned_ids))
            .order_by(desc(BookingProposal.created_at))
            .limit(limit)
        )
    ).all()
    prop_ids = [p.id for p in proposals]
    records = (
        (
            await session.scalars(
                select(BookingRecord)
                .where(BookingRecord.booking_proposal_id.in_(prop_ids))
                .order_by(desc(BookingRecord.created_at))
                .limit(limit)
            )
        ).all()
        if prop_ids
        else []
    )
    catalog_tickets = _fetch_catalog_bookings_sync(trip_ids=[str(i) for i in owned_ids], limit=limit)
    return {
        "past_trips": [
            {
                "trip_id": str(t.id),
                "route": f"{t.origin} -> {t.destination}",
                "dates": f"{t.departure_date.isoformat()} to {t.return_date.isoformat()}",
                "travellers": t.travellers,
                "budget_inr": float(t.budget),
            }
            for t in past_trips
        ],
        "booking_proposals": [
            {
                "id": str(p.id),
                "trip_id": str(p.trip_id),
                "category": p.candidate_category,
                "provider": p.provider_id,
                "amount_inr": round(p.total_payable_paise / 100),
                "status": p.status,
            }
            for p in proposals
        ],
        "confirmed_records": [
            {
                "id": str(r.id),
                "provider": r.provider_id,
                "confirmation_ref": r.provider_confirmation_ref,
                "status": r.status,
            }
            for r in records
        ],
        "catalog_tickets": catalog_tickets,
    }


async def get_behavior_summary(
    session: AsyncSession,
    *,
    profile_id: str,
    limit: int = 20,
) -> dict[str, Any]:
    if not profile_id or not profile_id.strip():
        return {"total_recent_events": 0, "emotion_distribution": {}, "frequent_tools": []}
    rows = (
        await session.scalars(
            select(ChitraguptBehaviorEvent)
            .where(ChitraguptBehaviorEvent.profile_id == profile_id.strip())
            .order_by(desc(ChitraguptBehaviorEvent.created_at))
            .limit(limit)
        )
    ).all()
    emotion_counts: dict[str, int] = {}
    tool_counts: dict[str, int] = {}
    for ev in rows:
        if ev.emotion_label:
            emotion_counts[ev.emotion_label] = emotion_counts.get(ev.emotion_label, 0) + 1
        tname = (ev.payload_json or {}).get("tool_name")
        if tname:
            tool_counts[str(tname)] = tool_counts.get(str(tname), 0) + 1
    return {
        "total_recent_events": len(rows),
        "emotion_distribution": emotion_counts,
        "frequent_tools": sorted(tool_counts.items(), key=lambda x: x[1], reverse=True)[:5],
    }


async def record_intent_signal(
    session: AsyncSession,
    *,
    intent: str,
    text_preview: str,
    profile_id: str,
    emotion_label: str | None = None,
    urgency_level: str | None = None,
    session_id: UUID | None = None,
    trip_id: UUID | None = None,
) -> None:
    """Persist user intent & behavioral signal so Chitragupt learns habits continuously."""
    await record_behavior_event(
        session,
        event_type="intent",
        profile_id=profile_id,
        session_id=session_id,
        trip_id=trip_id,
        emotion_label=emotion_label,
        urgency_level=urgency_level,
        payload={"intent": intent, "text_preview": (text_preview or "")[:140]},
    )


async def compute_user_habit_profile(
    session: AsyncSession,
    *,
    profile_id: str,
    authorized_trip_ids: list[UUID] | None = None,
) -> dict[str, Any]:
    """Synthesize durable user habits, preferred modes, average budget, intents & emotion profile strictly for profile_id."""
    if not profile_id or not profile_id.strip():
        return {
            "total_past_trips": 0, "total_memories": 0, "total_events_analyzed": 0,
            "avg_budget_inr": None, "frequent_destinations": [], "preferred_mode": "flexible",
            "diet_habits": [], "transport_habits": [], "dislikes": [], "top_intents": [],
            "frequent_tools": [], "dominant_emotion": "neutral",
        }
    clean_profile = profile_id.strip()
    memories = (
        await session.scalars(
            select(ChitraguptUserMemory)
            .where(ChitraguptUserMemory.profile_id == clean_profile)
            .order_by(desc(ChitraguptUserMemory.updated_at))
            .limit(40)
        )
    ).all()
    events = (
        await session.scalars(
            select(ChitraguptBehaviorEvent)
            .where(ChitraguptBehaviorEvent.profile_id == clean_profile)
            .order_by(desc(ChitraguptBehaviorEvent.created_at))
            .limit(80)
        )
    ).all()
    if authorized_trip_ids:
        trip_filter = (Trip.owner_profile_id == clean_profile) | (Trip.id.in_(authorized_trip_ids))
    else:
        trip_filter = Trip.owner_profile_id == clean_profile
    past_trips = (
        await session.scalars(select(Trip).where(trip_filter).order_by(desc(Trip.created_at)).limit(25))
    ).all()

    dest_counts: dict[str, int] = {}
    budgets: list[float] = []
    for t in past_trips:
        dest_counts[t.destination] = dest_counts.get(t.destination, 0) + 1
        budgets.append(float(t.budget))

    intent_counts: dict[str, int] = {}
    emotion_counts: dict[str, int] = {}
    tool_counts: dict[str, int] = {}
    for ev in events:
        if ev.emotion_label:
            emotion_counts[ev.emotion_label] = emotion_counts.get(ev.emotion_label, 0) + 1
        payload = ev.payload_json or {}
        if payload.get("intent"):
            k = str(payload["intent"])
            intent_counts[k] = intent_counts.get(k, 0) + 1
        if payload.get("tool_name"):
            tk = str(payload["tool_name"])
            tool_counts[tk] = tool_counts.get(tk, 0) + 1

    diet_habits = [m.memory_key for m in memories if m.memory_type == "food_habit"]
    transport_habits = [m.memory_key for m in memories if m.memory_type == "transport_habit"]
    dislikes = [m.memory_key for m in memories if m.memory_type == "dislike"]
    preferred_mode = (
        "RAIL" if any("rail" in h or "berth" in h for h in transport_habits)
        else "FLIGHT" if any("flight" in h for h in transport_habits)
        else ("avoid_bus" if any("bus" in d for d in dislikes) else "flexible")
    )
    dominant_emotion = max(emotion_counts.items(), key=lambda x: x[1])[0] if emotion_counts else "neutral"

    return {
        "total_past_trips": len(past_trips),
        "total_memories": len(memories),
        "total_events_analyzed": len(events),
        "avg_budget_inr": round(sum(budgets) / len(budgets)) if budgets else None,
        "frequent_destinations": [k for k, _ in sorted(dest_counts.items(), key=lambda x: x[1], reverse=True)[:5]],
        "preferred_mode": preferred_mode,
        "diet_habits": diet_habits,
        "transport_habits": transport_habits,
        "dislikes": dislikes,
        "top_intents": [k for k, _ in sorted(intent_counts.items(), key=lambda x: x[1], reverse=True)[:5]],
        "frequent_tools": [k for k, _ in sorted(tool_counts.items(), key=lambda x: x[1], reverse=True)[:5]],
        "dominant_emotion": dominant_emotion,
    }
