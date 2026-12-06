"""Transactional conversation persistence service."""

from datetime import datetime, timezone
import hashlib
import json
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import AppError
from app.db.models.conversation import Conversation, ConversationMessage
from app.schemas.conversation import (
    ConversationMessageCreateRequest,
    ConversationMessageCreateResponse,
    ConversationMessageOut,
    ConversationResponse,
)


def _message_request_hash(payload: ConversationMessageCreateRequest) -> str:
    canonical = json.dumps(
        {"content": payload.content, "message_type": payload.message_type},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


async def get_conversation_history(
    session: AsyncSession,
    trip_id: UUID,
    *,
    limit: int = 50,
    offset: int = 0,
) -> ConversationResponse:
    conv = await session.scalar(
        select(Conversation).where(Conversation.trip_id == trip_id)
    )
    if conv is None:
        return ConversationResponse(
            conversation_id=None,
            trip_id=trip_id,
            status="active",
            total_messages=0,
            limit=limit,
            offset=offset,
            messages=[],
            last_message_at=None,
        )

    total = await session.scalar(
        select(func.count(ConversationMessage.id)).where(
            ConversationMessage.conversation_id == conv.id
        )
    )
    rows = (
        await session.scalars(
            select(ConversationMessage)
            .where(ConversationMessage.conversation_id == conv.id)
            .order_by(ConversationMessage.sequence_number.asc())
            .offset(offset)
            .limit(limit)
        )
    ).all()

    return ConversationResponse(
        conversation_id=conv.id,
        trip_id=trip_id,
        status=conv.status,
        total_messages=int(total or 0),
        limit=limit,
        offset=offset,
        last_message_at=conv.last_message_at,
        messages=[
            ConversationMessageOut(
                id=m.id,
                conversation_id=m.conversation_id,
                role=m.role,  # type: ignore[arg-type]
                content=m.content,
                message_type=m.message_type,  # type: ignore[arg-type]
                status=m.status,  # type: ignore[arg-type]
                sequence_number=m.sequence_number,
                metadata=m.metadata_json,
                created_at=m.created_at,
            )
            for m in rows
        ],
    )


async def submit_user_message(
    session: AsyncSession,
    trip_id: UUID,
    payload: ConversationMessageCreateRequest,
) -> ConversationMessageCreateResponse:
    now = _utcnow()
    # Race-safe conversation creation
    stmt = (
        pg_insert(Conversation)
        .values(
            id=uuid4(),
            trip_id=trip_id,
            status="active",
            created_at=now,
            updated_at=now,
        )
        .on_conflict_do_nothing(index_elements=["trip_id"])
    )
    await session.execute(stmt)

    conv = await session.scalar(
        select(Conversation)
        .where(Conversation.trip_id == trip_id)
        .with_for_update()
    )
    assert conv is not None

    req_hash = _message_request_hash(payload)
    if payload.idempotency_key is not None:
        existing = await session.scalar(
            select(ConversationMessage).where(
                ConversationMessage.conversation_id == conv.id,
                ConversationMessage.idempotency_key == payload.idempotency_key,
            )
        )
        if existing is not None:
            stored_hash = (existing.metadata_json or {}).get("request_hash")
            if stored_hash is not None and stored_hash != req_hash:
                raise AppError(
                    "idempotency_key_conflict",
                    "Idempotency key was already used with a different message payload",
                    409,
                )
            if stored_hash is None and (
                existing.content != payload.content
                or existing.message_type != payload.message_type
            ):
                raise AppError(
                    "idempotency_key_conflict",
                    "Idempotency key was already used with a different message payload",
                    409,
                )
            return ConversationMessageCreateResponse(
                message_id=existing.id,
                conversation_id=conv.id,
                trip_id=trip_id,
                status=existing.status,  # type: ignore[arg-type]
                sequence_number=existing.sequence_number,
                created_at=existing.created_at,
            )

    max_seq = await session.scalar(
        select(func.coalesce(func.max(ConversationMessage.sequence_number), 0)).where(
            ConversationMessage.conversation_id == conv.id
        )
    )
    next_seq = int(max_seq or 0) + 1

    meta = dict(payload.metadata)
    if payload.idempotency_key is not None:
        meta["request_hash"] = req_hash

    msg = ConversationMessage(
        id=uuid4(),
        conversation_id=conv.id,
        role="user",
        content=payload.content,
        message_type=payload.message_type,
        status="accepted",
        idempotency_key=payload.idempotency_key,
        metadata_json=meta,
        sequence_number=next_seq,
        created_at=now,
    )
    session.add(msg)
    conv.updated_at = now
    conv.last_message_at = now
    await session.flush()

    return ConversationMessageCreateResponse(
        message_id=msg.id,
        conversation_id=conv.id,
        trip_id=trip_id,
        status="accepted",
        sequence_number=msg.sequence_number,
        created_at=msg.created_at,
    )
