"""FastAPI routes for GENIE — CHITRAGUPT (Gemini Live 1 session + tool bridge)."""

from __future__ import annotations

import hashlib
import hmac
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
import json
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import AppError
from app.core.config import settings
from app.db.engine import async_session_factory
from app.db.models.chitragupt import ChitraguptSession, ChitraguptToolAuditLog
from app.db.models.conversation import ConversationMessage
from app.db.models.trip import Trip
from app.db.models.workflow_run import WorkflowRun
from app.schemas.chitragupt import (
    ChitraguptAuditItemOut,
    ChitraguptCommandRequest,
    ChitraguptCommandResponse,
    ChitraguptConfirmationActionRequest,
    ChitraguptMemoryCreateRequest,
    ChitraguptSessionCreateRequest,
    ChitraguptSessionCreateResponse,
    ChitraguptToolExecuteRequest,
    ChitraguptToolExecuteResponse,
    ChitraguptTranscriptSyncRequest,
)
from app.schemas.conversation import ConversationMessageCreateRequest
from app.services.chitragupt_command import execute_chitragupt_command
from app.services.chitragupt_live import (
    close_chitragupt_session,
    create_chitragupt_session,
    recreate_chitragupt_session_with_thinking,
)
from app.services.thinking_level_selector import normalize_thinking_level, select_thinking_level
from app.tools.planner_mcp_server import list_mcp_planner_tools
from app.services.chitragupt_brain import (
    get_brain_readiness,
)
from app.services.chitragupt_memory import (
    compute_user_habit_profile,
    delete_user_memory,
    get_behavior_summary,
    get_past_bookings_context,
    recall_relevant_memories,
    upsert_user_memory,
)
from app.services.chitragupt_tools import TOOL_REGISTRY, execute_chitragupt_tool
from app.services.conversation import submit_user_message
from app.workflows.runtime import WorkflowRuntime

chitragupt_router = APIRouter(prefix="/api/chitragupt", tags=["chitragupt"])

TRIP_TOKEN_HEADER = "X-Trip-Access-Token"
SESSION_TOKEN_HEADER = "X-Chitragupt-Session-Token"


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


async def _get_session():
    async with async_session_factory() as session:
        yield session


def _get_runtime(request: Request) -> WorkflowRuntime | None:
    return getattr(request.app.state, "workflow_runtime", None)


def _require_trip_access(request: Request, trip: Trip) -> None:
    if trip.access_token_hash is None:
        raise AppError("trip_access_not_configured", "Trip access token not configured", 403)
    supplied = request.headers.get(TRIP_TOKEN_HEADER)
    if not supplied:
        raise AppError("missing_access_token", f"{TRIP_TOKEN_HEADER} header is required", 401)
    if not hmac.compare_digest(trip.access_token_hash, _hash_token(supplied)):
        raise AppError("invalid_access_token", "Trip access token is invalid", 403)


def _require_cg_session_access(request: Request, cg_session: ChitraguptSession) -> None:
    supplied = request.headers.get(SESSION_TOKEN_HEADER)
    if not supplied:
        raise AppError("missing_session_token", f"{SESSION_TOKEN_HEADER} header is required", 401)
    if not hmac.compare_digest(cg_session.session_token_hash, _hash_token(supplied)):
        raise AppError("invalid_session_token", "Chitragupt session token is invalid", 403)


@chitragupt_router.post("/sessions", response_model=ChitraguptSessionCreateResponse)
async def start_chitragupt_session(
    payload: ChitraguptSessionCreateRequest,
    request: Request,
    session: AsyncSession = Depends(_get_session),
) -> ChitraguptSessionCreateResponse:
    async with session.begin():
        trip: Trip | None = None
        run: WorkflowRun | None = None
        if payload.trip_id is not None:
            trip = await session.get(Trip, payload.trip_id)
            if trip is None:
                raise AppError("trip_not_found", "Trip not found", 404)
            _require_trip_access(request, trip)
            run = await session.scalar(select(WorkflowRun).where(WorkflowRun.trip_id == trip.id))

        try:
            cg_session, session_token, client_token, live_supported, degraded_reason = (
                await create_chitragupt_session(
                    session=session,
                    trip=trip,
                    run=run,
                    language_code=payload.language_code,
                    current_page=payload.current_page,
                    origin=payload.origin,
                    destination=payload.destination,
                    preferred_voice=payload.preferred_voice,
                    screen_state=payload.screen_state,
                )
            )
        except PermissionError as exc:
            raise AppError("session_limit_reached", str(exc), 429) from exc

        return ChitraguptSessionCreateResponse(
            session_id=cg_session.id,
            interaction_id=cg_session.interaction_id,
            client_token=client_token,
            expires_at=cg_session.client_token_expires_at,
            model=cg_session.model,
            voice=cg_session.voice,
            language_code=cg_session.language_code,
            session_access_token=session_token,
            tools_count=len(TOOL_REGISTRY),
            live_supported=live_supported,
            degraded_reason=degraded_reason,
            thinking_level=normalize_thinking_level(settings.gemini_live_thinking_level if hasattr(settings, "gemini_live_thinking_level") else "low", fallback="low"),
            task_type="live_voice_session",
            trip_id=cg_session.trip_id,
            conversation_id=cg_session.conversation_id,
        )


@chitragupt_router.post("/sessions/{session_id}/thinking-level")
async def upgrade_session_thinking_level(
    session_id: UUID,
    payload: dict,
    request: Request,
    session: AsyncSession = Depends(_get_session),
) -> dict:
    """Controlled Live session upgrade preserving turns, plan draft, and trip context."""
    text = str(payload.get("text") or "").strip()
    async with session.begin():
        prev = await session.get(ChitraguptSession, session_id)
        if prev is None:
            raise AppError("session_not_found", "Chitragupt session not found", 404)
        _require_cg_session_access(request, prev)
        trip: Trip | None = None
        run: WorkflowRun | None = None
        if prev.trip_id is not None:
            trip = await session.get(Trip, prev.trip_id)
            if trip is not None:
                _require_trip_access(request, trip)
                run = await session.scalar(select(WorkflowRun).where(WorkflowRun.trip_id == trip.id))
        new_sess, new_tok, client_tok, live_ok, reason, decision = (
            await recreate_chitragupt_session_with_thinking(
                session=session,
                previous_session=prev,
                trip=trip,
                run=run,
                target_text=text,
            )
        )
        return {
            "session_id": str(new_sess.id),
            "session_access_token": new_tok,
            "interaction_id": new_sess.interaction_id,
            "client_token": client_tok,
            "live_supported": live_ok,
            "degraded_reason": reason,
            "thinking": decision,
            "preserved_turns_count": len(new_sess.conversation_turns_json or []),
            "plan_draft": dict(new_sess.plan_draft_json or {}),
        }


@chitragupt_router.post("/sessions/{session_id}/close")
async def end_chitragupt_session(
    session_id: UUID,
    request: Request,
    session: AsyncSession = Depends(_get_session),
) -> dict:
    async with session.begin():
        cg_session = await session.get(ChitraguptSession, session_id)
        if cg_session is None:
            raise AppError("session_not_found", "Chitragupt session not found", 404)
        _require_cg_session_access(request, cg_session)
        await close_chitragupt_session(session, cg_session)
    return {"session_id": str(session_id), "status": "closed"}


@chitragupt_router.post("/tools/execute", response_model=ChitraguptToolExecuteResponse)
async def execute_tool_bridge(
    payload: ChitraguptToolExecuteRequest,
    request: Request,
    session: AsyncSession = Depends(_get_session),
) -> ChitraguptToolExecuteResponse:
    runtime = _get_runtime(request)
    async with session.begin():
        cg_session = await session.get(ChitraguptSession, payload.session_id)
        if cg_session is None:
            raise AppError("session_not_found", "Chitragupt session not found", 404)
        _require_cg_session_access(request, cg_session)
        if cg_session.status != "active":
            raise AppError("session_inactive", "Chitragupt session is no longer active", 409)

        effective_trip_id = payload.trip_id or cg_session.trip_id
        trip: Trip | None = None
        if effective_trip_id is not None:
            trip = await session.get(Trip, effective_trip_id)
            if trip is None:
                raise AppError("trip_not_found", "Trip not found", 404)
            _require_trip_access(request, trip)
            cg_session.trip_id = trip.id

        return await execute_chitragupt_tool(
            session=session,
            cg_session=cg_session,
            tool_call_id=payload.tool_call_id,
            tool_name=payload.tool_name,
            raw_arguments=payload.arguments,
            trip=trip,
            runtime=runtime,
            idempotency_key=payload.idempotency_key,
            screen_state=payload.screen_state,
        )


@chitragupt_router.post("/confirm", response_model=ChitraguptToolExecuteResponse)
async def confirm_hitl_action(
    payload: ChitraguptConfirmationActionRequest,
    request: Request,
    session: AsyncSession = Depends(_get_session),
) -> ChitraguptToolExecuteResponse:
    runtime = _get_runtime(request)
    async with session.begin():
        cg_session = await session.get(ChitraguptSession, payload.session_id)
        if cg_session is None:
            raise AppError("session_not_found", "Chitragupt session not found", 404)
        _require_cg_session_access(request, cg_session)

        audit = await session.get(ChitraguptToolAuditLog, payload.audit_id, with_for_update=True)
        if audit is None or audit.session_id != cg_session.id:
            raise AppError("audit_not_found", "Pending confirmation not found", 404)
        if audit.confirmation_status != "pending" or not audit.confirmation_token_hash:
            raise AppError("confirmation_already_resolved", "This confirmation has already been processed or expired", 409)
        if not hmac.compare_digest(audit.confirmation_token_hash, _hash_token(payload.confirmation_token)):
            raise AppError("invalid_confirmation_token", "Confirmation token is invalid", 403)

        effective_trip_id = payload.trip_id or audit.trip_id or cg_session.trip_id
        trip: Trip | None = None
        if effective_trip_id is not None:
            trip = await session.get(Trip, effective_trip_id)
            if trip is None:
                raise AppError("trip_not_found", "Trip not found", 404)
            _require_trip_access(request, trip)

        if payload.action == "cancel":
            audit.confirmation_status = "cancelled"
            audit.execution_status = "blocked"
            audit.confirmation_token_hash = None
            audit.result_summary = "Cancelled by user confirmation control"
            await session.flush()
            return ChitraguptToolExecuteResponse(
                audit_id=audit.id,
                tool_call_id=audit.tool_call_id,
                tool_name=audit.tool_name,
                status="blocked",
                requires_confirmation=True,
                result={"cancelled": True, "message": "Action cancelled safely."},
            )

        # Finding 7 (P1): Consume single-use HITL confirmation token ATOMICALLY & COMMIT
        # BEFORE executing any side effect so failures can never leave a replayable token!
        audit.confirmation_status = "consumed"
        audit.confirmation_token_hash = None
        audit_id_val = audit.id
        tool_call_id_val = audit.tool_call_id
        tool_name_val = audit.tool_name
        raw_args_val = dict(audit.arguments_json or {})
        idem_key_val = audit.idempotency_key
        cg_session_id_val = cg_session.id
        trip_id_val = trip.id if trip else None

    async with session.begin():
        audit_exec = await session.get(ChitraguptToolAuditLog, audit_id_val, with_for_update=True)
        cg_exec = await session.get(ChitraguptSession, cg_session_id_val)
        trip_exec = await session.get(Trip, trip_id_val) if trip_id_val is not None else None
        assert audit_exec is not None and cg_exec is not None
        return await execute_chitragupt_tool(
            session=session,
            cg_session=cg_exec,
            tool_call_id=tool_call_id_val,
            tool_name=tool_name_val,
            raw_arguments=raw_args_val,
            trip=trip_exec,
            runtime=runtime,
            idempotency_key=idem_key_val,
            confirmed_audit=audit_exec,
        )


@chitragupt_router.post("/transcript")
async def sync_transcript(
    payload: ChitraguptTranscriptSyncRequest,
    request: Request,
    session: AsyncSession = Depends(_get_session),
) -> dict:
    async with session.begin():
        cg_session = await session.get(ChitraguptSession, payload.session_id)
        if cg_session is None:
            raise AppError("session_not_found", "Chitragupt session not found", 404)
        _require_cg_session_access(request, cg_session)

        trip = await session.get(Trip, payload.trip_id)
        if trip is None:
            raise AppError("trip_not_found", "Trip not found", 404)
        _require_trip_access(request, trip)

        res = await submit_user_message(
            session,
            trip.id,
            ConversationMessageCreateRequest(
                content=payload.content,
                idempotency_key=payload.idempotency_key,
            ),
        )
        msg = await session.get(ConversationMessage, res.message_id)
        if msg is not None:
            msg.role = payload.role
            msg.status = "completed"
            meta = dict(msg.metadata_json or {})
            meta.update(
                {
                    "source": payload.source,
                    "language_code": payload.language_code or cg_session.language_code,
                    "chitragupt_session_id": str(cg_session.id),
                }
            )
            msg.metadata_json = meta
        cg_session.trip_id = trip.id
        cg_session.conversation_id = res.conversation_id
        await session.flush()

    return {
        "conversation_id": str(res.conversation_id),
        "message_id": str(res.message_id),
        "status": "synced",
    }


@chitragupt_router.get("/sessions/{session_id}/audit", response_model=list[ChitraguptAuditItemOut])
async def get_session_audit(
    session_id: UUID,
    request: Request,
    session: AsyncSession = Depends(_get_session),
) -> list[ChitraguptAuditItemOut]:
    cg_session = await session.get(ChitraguptSession, session_id)
    if cg_session is None:
        raise AppError("session_not_found", "Chitragupt session not found", 404)
    _require_cg_session_access(request, cg_session)
    rows = (
        await session.scalars(
            select(ChitraguptToolAuditLog)
            .where(ChitraguptToolAuditLog.session_id == session_id)
            .order_by(ChitraguptToolAuditLog.created_at.desc())
            .limit(30)
        )
    ).all()
    return [
        ChitraguptAuditItemOut(
            id=r.id,
            tool_name=r.tool_name,
            tool_call_id=r.tool_call_id,
            requires_confirmation=r.requires_confirmation,
            confirmation_status=r.confirmation_status,
            execution_status=r.execution_status,
            result_summary=r.result_summary,
            error_code=r.error_code,
            duration_ms=r.duration_ms,
            created_at=r.created_at,
        )
        for r in rows
    ]


@chitragupt_router.post("/command", response_model=ChitraguptCommandResponse)
async def run_chitragupt_command(
    payload: ChitraguptCommandRequest,
    request: Request,
    session: AsyncSession = Depends(_get_session),
) -> ChitraguptCommandResponse:
    runtime = _get_runtime(request)
    async with session.begin():
        trip: Trip | None = None
        run: WorkflowRun | None = None
        if payload.trip_id is not None:
            trip = await session.get(Trip, payload.trip_id)
            if trip is None:
                raise AppError("trip_not_found", "Trip not found", 404)
            _require_trip_access(request, trip)
            run = await session.scalar(select(WorkflowRun).where(WorkflowRun.trip_id == trip.id))

        cg_session: ChitraguptSession | None = None
        session_access_token: str | None = request.headers.get(SESSION_TOKEN_HEADER)
        if payload.session_id is not None:
            cg_session = await session.get(ChitraguptSession, payload.session_id)
            if cg_session is not None:
                if session_access_token:
                    _require_cg_session_access(request, cg_session)
                else:
                    cg_session = None

        if cg_session is None or cg_session.status != "active" or not session_access_token:
            import secrets
            from datetime import datetime, timedelta, timezone
            from uuid import uuid4
            from app.core.config import settings

            now = datetime.now(timezone.utc)
            new_sid = uuid4()
            owner_profile = (
                (trip.owner_profile_id or f"trip:{trip.id}")
                if trip is not None
                else f"guest:{new_sid}"
            )
            if trip is not None and not trip.owner_profile_id:
                trip.owner_profile_id = owner_profile
            session_access_token = secrets.token_urlsafe(32)
            cg_session = ChitraguptSession(
                id=new_sid,
                trip_id=trip.id if trip else None,
                owner_profile_id=owner_profile,
                conversation_id=None,
                interaction_id=None,
                model=settings.gemini_live_model,
                voice=settings.gemini_live_voice,
                language_code=payload.language_code,
                current_page=payload.current_page,
                status="active",
                session_token_hash=_hash_token(session_access_token),
                client_token_expires_at=now + timedelta(seconds=settings.gemini_live_session_ttl_seconds),
                created_at=now,
            )
            session.add(cg_session)
            await session.flush()
        else:
            if trip is not None and cg_session.trip_id is None:
                cg_session.trip_id = trip.id
            cg_session.current_page = payload.current_page
            cg_session.language_code = payload.language_code

        return await execute_chitragupt_command(
            session=session,
            cg_session=cg_session,
            session_access_token=session_access_token,
            text=payload.text,
            trip=trip,
            run=run,
            runtime=runtime,
            current_page=payload.current_page,
            language_code=payload.language_code,
            source=payload.source,
            origin=payload.origin,
            destination=payload.destination,
            screen_state=payload.screen_state,
        )


@chitragupt_router.post("/command/stream")
async def stream_chitragupt_command(
    payload: ChitraguptCommandRequest,
    request: Request,
    session: AsyncSession = Depends(_get_session),
) -> StreamingResponse:
    """Real-time SSE stream emitting live stage, tool, ui_action, and final frames with zero polling lag."""
    runtime = _get_runtime(request)

    async def _sse_gen():
        def _fmt(event_name: str, data: dict) -> str:
            return f"event: {event_name}\ndata: {json.dumps(data, default=str)}\n\n"

        preview_decision = select_thinking_level(payload.text, has_active_trip=payload.trip_id is not None)
        yield _fmt(
            "stage",
            {
                "stage": "parsing",
                "label": "Understanding request & family constraints...",
                **preview_decision.to_public_metadata(status="processing"),
            },
        )
        async with session.begin():
            trip: Trip | None = None
            run: WorkflowRun | None = None
            if payload.trip_id is not None:
                trip = await session.get(Trip, payload.trip_id)
                if trip is None:
                    yield _fmt("error", {"message": "Trip not found"})
                    return
                _require_trip_access(request, trip)
                run = await session.scalar(select(WorkflowRun).where(WorkflowRun.trip_id == trip.id))

            cg_session: ChitraguptSession | None = None
            session_access_token: str | None = request.headers.get(SESSION_TOKEN_HEADER)
            if payload.session_id is not None:
                cg_session = await session.get(ChitraguptSession, payload.session_id)
                if cg_session is not None:
                    if session_access_token:
                        _require_cg_session_access(request, cg_session)
                    else:
                        cg_session = None

            if cg_session is None or cg_session.status != "active" or not session_access_token:
                import secrets
                from datetime import datetime, timedelta, timezone
                from uuid import uuid4
                from app.core.config import settings

                now = datetime.now(timezone.utc)
                new_sid = uuid4()
                owner_profile = (
                    (trip.owner_profile_id or f"trip:{trip.id}")
                    if trip is not None
                    else f"guest:{new_sid}"
                )
                if trip is not None and not trip.owner_profile_id:
                    trip.owner_profile_id = owner_profile
                session_access_token = secrets.token_urlsafe(32)
                cg_session = ChitraguptSession(
                    id=new_sid,
                    trip_id=trip.id if trip else None,
                    owner_profile_id=owner_profile,
                    conversation_id=None,
                    interaction_id=None,
                    model=settings.gemini_live_model,
                    voice=settings.gemini_live_voice,
                    language_code=payload.language_code,
                    current_page=payload.current_page,
                    status="active",
                    session_token_hash=_hash_token(session_access_token),
                    client_token_expires_at=now + timedelta(seconds=settings.gemini_live_session_ttl_seconds),
                    created_at=now,
                )
                session.add(cg_session)
                await session.flush()
            else:
                if trip is not None and cg_session.trip_id is None:
                    cg_session.trip_id = trip.id
                cg_session.current_page = payload.current_page
                cg_session.language_code = payload.language_code

            yield _fmt("stage", {"stage": "executing", "label": "Orchestrating Plan & Launch stages, LangGraph & AutoGen..."})

            res = await execute_chitragupt_command(
                session=session,
                cg_session=cg_session,
                session_access_token=session_access_token,
                text=payload.text,
                trip=trip,
                run=run,
                runtime=runtime,
                current_page=payload.current_page,
                language_code=payload.language_code,
                source=payload.source,
                origin=payload.origin,
                destination=payload.destination,
                screen_state=payload.screen_state,
            )

        # Emit each tool and UI action sequentially for smooth live UI replay with zero manual refresh
        for tool in res.executed_tools:
            yield _fmt("tool", tool.model_dump(mode="json"))
        for action in res.ui_actions:
            yield _fmt("ui_action", action.model_dump(mode="json"))
        yield _fmt("final", res.model_dump(mode="json"))

    return StreamingResponse(
        _sse_gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


async def _resolve_authorized_profile_id(
    request: Request,
    session: AsyncSession,
    *,
    session_id: UUID | None = None,
    trip_id: UUID | None = None,
) -> tuple[str, list[UUID] | None]:
    """Resolve strict owner_profile_id from an authenticated session or trip token (never 'default')."""
    supplied_sess_tok = request.headers.get(SESSION_TOKEN_HEADER)
    if supplied_sess_tok:
        tok_hash = _hash_token(supplied_sess_tok)
        stmt = select(ChitraguptSession).where(ChitraguptSession.session_token_hash == tok_hash)
        if session_id is not None:
            stmt = stmt.where(ChitraguptSession.id == session_id)
        cg = await session.scalar(stmt)
        if cg is None:
            raise AppError("invalid_session_token", "Chitragupt session token is invalid", 403)
        profile = cg.owner_profile_id or f"guest:{cg.id}"
        auth_ids = [cg.trip_id] if cg.trip_id is not None else None
        return profile, auth_ids

    supplied_trip_tok = request.headers.get(TRIP_TOKEN_HEADER)
    if supplied_trip_tok and trip_id is not None:
        trip = await session.get(Trip, trip_id)
        if trip is None:
            raise AppError("trip_not_found", "Trip not found", 404)
        _require_trip_access(request, trip)
        return trip.owner_profile_id or f"trip:{trip.id}", [trip.id]

    raise AppError(
        "unauthorized",
        f"{SESSION_TOKEN_HEADER} or {TRIP_TOKEN_HEADER} (with trip_id) is required for private memory access",
        401,
    )


@chitragupt_router.get("/brain/status")
async def get_chitragupt_brain_status(
    request: Request,
    trip_id: UUID | None = None,
    session: AsyncSession = Depends(_get_session),
) -> dict:
    """Return configured LLM adapters (Gemini/Groq/Ollama), live web search readiness, and caller-scoped habits."""
    habits: dict = {}
    if request.headers.get(SESSION_TOKEN_HEADER) or (request.headers.get(TRIP_TOKEN_HEADER) and trip_id):
        profile_id, auth_ids = await _resolve_authorized_profile_id(request, session, trip_id=trip_id)
        habits = await compute_user_habit_profile(
            session, profile_id=profile_id, authorized_trip_ids=auth_ids
        )
    return {
        **get_brain_readiness(),
        "learned_habits": habits,
        "tools_count": len(TOOL_REGISTRY),
    }


@chitragupt_router.get("/mcp/planner-tools")
async def get_mcp_planner_manifest() -> dict:
    """Expose the MCP planner tool server manifest used by Chitragupt & AI agents."""
    tools = list_mcp_planner_tools()
    return {"server": "travel-genie-planner-mcp", "count": len(tools), "tools": tools}


@chitragupt_router.get("/memory")
async def get_chitragupt_memory(
    request: Request,
    query: str = "",
    limit: int = 20,
    trip_id: UUID | None = None,
    session_id: UUID | None = None,
    session: AsyncSession = Depends(_get_session),
) -> dict:
    safe_limit = max(1, min(50, limit))
    profile_id, auth_ids = await _resolve_authorized_profile_id(
        request, session, session_id=session_id, trip_id=trip_id
    )
    memories = await recall_relevant_memories(session, profile_id=profile_id, query=query, limit=safe_limit)
    behavior = await get_behavior_summary(session, profile_id=profile_id, limit=30)
    past_bookings = await get_past_bookings_context(
        session, profile_id=profile_id, authorized_trip_ids=auth_ids, limit=10
    )
    return {
        "memories": memories,
        "behavior": behavior,
        "past_bookings": past_bookings,
    }


@chitragupt_router.post("/memory")
async def create_chitragupt_memory(
    payload: ChitraguptMemoryCreateRequest,
    request: Request,
    session: AsyncSession = Depends(_get_session),
) -> dict:
    async with session.begin():
        profile_id, _auth_ids = await _resolve_authorized_profile_id(
            request, session, trip_id=payload.trip_id
        )
        row = await upsert_user_memory(
            session,
            profile_id=profile_id,
            memory_type=payload.memory_type,
            memory_key=payload.memory_key,
            content=payload.content,
            trip_id=payload.trip_id,
            source="explicit",
            confidence=1.0,
        )
    return {
        "id": str(row.id),
        "memory_type": row.memory_type,
        "memory_key": row.memory_key,
        "content": row.content,
        "confidence": row.confidence,
        "source": row.source,
        "updated_at": row.updated_at.isoformat(),
    }


@chitragupt_router.delete("/memory/{memory_id}")
async def remove_chitragupt_memory(
    memory_id: UUID,
    request: Request,
    trip_id: UUID | None = None,
    session: AsyncSession = Depends(_get_session),
) -> dict:
    async with session.begin():
        profile_id, _auth_ids = await _resolve_authorized_profile_id(
            request, session, trip_id=trip_id
        )
        deleted = await delete_user_memory(session, memory_id=memory_id, profile_id=profile_id)
    if not deleted:
        raise AppError("memory_not_found", "Memory entry not found", 404)
    return {"id": str(memory_id), "deleted": True}
