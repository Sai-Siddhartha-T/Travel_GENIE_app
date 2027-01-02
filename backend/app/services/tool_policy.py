"""Unified Tool Policy & Governance Engine for CHITRAGUPT, MCP, and A2A.

Provides declarative RBAC scopes, risk tiers, idempotency declarations,
secret-injection boundaries (never exposing raw secrets inside tool payloads),
and fail-closed HITL enforcement across all registered tools.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Literal

RiskTier = Literal["read", "write", "financial"]


@dataclass(frozen=True, slots=True)
class ToolPolicy:
    name: str
    category: str
    risk_tier: RiskTier
    idempotent: bool
    requires_confirmation: bool
    required_scopes: tuple[str, ...] = ("trip:read",)
    injects_secrets: tuple[str, ...] = ()
    a2a_allowed: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


_EXPLICIT_POLICIES: dict[str, dict[str, Any]] = {
    "approve_itinerary": {
        "category": "approval",
        "risk_tier": "write",
        "idempotent": True,
        "requires_confirmation": True,
        "required_scopes": ("trip:write", "trip:approve"),
        "a2a_allowed": False,
    },
    "authorize_booking": {
        "category": "booking",
        "risk_tier": "financial",
        "idempotent": True,
        "requires_confirmation": True,
        "required_scopes": ("booking:authorize",),
        "injects_secrets": ("HOTELBEDS_HOTEL_API_KEY",),
        "a2a_allowed": False,
    },
    "initiate_payment": {
        "category": "payment",
        "risk_tier": "financial",
        "idempotent": True,
        "requires_confirmation": True,
        "required_scopes": ("payment:write",),
        "injects_secrets": ("RAZORPAY_API_KEY", "RAZORPAY_KEY_SECRET"),
        "a2a_allowed": False,
    },
    "prepare_booking_proposal": {
        "category": "booking",
        "risk_tier": "write",
        "idempotent": True,
        "requires_confirmation": False,
        "required_scopes": ("booking:write",),
        "a2a_allowed": False,
    },
    "prepare_ola_ride": {
        "category": "mobility",
        "risk_tier": "financial",
        "idempotent": False,
        "requires_confirmation": True,
        "required_scopes": ("mobility:book",),
        "a2a_allowed": False,
    },
}


def _infer_policy(name: str, spec_requires_confirmation: bool) -> ToolPolicy:
    if name in _EXPLICIT_POLICIES:
        cfg = _EXPLICIT_POLICIES[name]
        return ToolPolicy(
            name=name,
            category=cfg["category"],
            risk_tier=cfg["risk_tier"],
            idempotent=cfg["idempotent"],
            requires_confirmation=cfg["requires_confirmation"] or spec_requires_confirmation,
            required_scopes=cfg["required_scopes"],
            injects_secrets=cfg.get("injects_secrets", ()),
            a2a_allowed=cfg["a2a_allowed"],
        )

    low = name.casefold()
    if any(tok in low for tok in ("screen", "navigate", "select_discover", "update_plan_draft", "highlight", "ui_")):
        is_mut = any(tok in low for tok in ("navigate", "select_", "update_", "set_", "click", "open_"))
        return ToolPolicy(
            name=name,
            category="ui_control",
            risk_tier="write" if is_mut else "read",
            idempotent=True,
            requires_confirmation=spec_requires_confirmation,
            required_scopes=("ui:control",) if is_mut else ("ui:read",),
            a2a_allowed=False,
        )
    if any(tok in low for tok in ("search_", "get_", "list_", "lookup", "compare_", "calculate_", "check_", "find_", "ask_", "read_")):
        secrets: tuple[str, ...] = ()
        if "flight" in low or "world" in low or "hotel" in low:
            secrets = ("SERPAPI_API_KEY",)
        elif "route" in low:
            secrets = ("ORS_API_KEY",)
        return ToolPolicy(
            name=name,
            category="discovery",
            risk_tier="read",
            idempotent=True,
            requires_confirmation=spec_requires_confirmation,
            required_scopes=("trip:read",),
            injects_secrets=secrets,
            a2a_allowed=not spec_requires_confirmation and "memory" not in low and "booking" not in low,
        )
    if any(tok in low for tok in ("memory", "remember", "preference", "habit")):
        is_write = any(tok in low for tok in ("save", "upsert", "remember", "delete", "forget", "set"))
        return ToolPolicy(
            name=name,
            category="memory",
            risk_tier="write" if is_write else "read",
            idempotent=True,
            requires_confirmation=spec_requires_confirmation,
            required_scopes=("memory:write",) if is_write else ("memory:read",),
            a2a_allowed=False,
        )
    if any(tok in low for tok in ("pay", "refund", "book", "cancel_booking", "ola")):
        return ToolPolicy(
            name=name,
            category="booking",
            risk_tier="financial",
            idempotent=False,
            requires_confirmation=True,
            required_scopes=("booking:write",),
            a2a_allowed=False,
        )
    if any(tok in low for tok in ("create_", "update_", "modify_", "delete_", "remove_", "add_", "move_", "replan", "reorder", "apply_", "generate_", "optimize_", "prepare_")):
        return ToolPolicy(
            name=name,
            category="trip_mutation",
            risk_tier="write",
            idempotent=low.startswith(("update_", "reorder_", "optimize_")),
            requires_confirmation=spec_requires_confirmation,
            required_scopes=("trip:write",),
            a2a_allowed=False,
        )
    return ToolPolicy(
        name=name,
        category="general",
        risk_tier="read" if not spec_requires_confirmation else "write",
        idempotent=not spec_requires_confirmation,
        requires_confirmation=spec_requires_confirmation,
        required_scopes=("trip:read",) if not spec_requires_confirmation else ("trip:write",),
        a2a_allowed=False,
    )


def get_tool_policy(tool_name: str, registry: dict[str, Any] | None = None) -> ToolPolicy:
    """Return explicit policy for tool_name; unknown tools FAIL CLOSED as write+HITL."""
    if registry is None:
        from app.services.chitragupt_tools import TOOL_REGISTRY

        registry = TOOL_REGISTRY
    spec = registry.get(tool_name)
    if spec is None:
        return ToolPolicy(
            name=tool_name,
            category="unknown",
            risk_tier="write",
            idempotent=False,
            requires_confirmation=True,
            required_scopes=("admin:deny",),
            a2a_allowed=False,
        )
    return _infer_policy(tool_name, bool(getattr(spec, "requires_confirmation", False)))


def authorize_tool_call(
    tool_name: str,
    *,
    actor_scopes: set[str] | frozenset[str] = frozenset({"trip:read", "trip:write", "trip:approve", "ui:read", "ui:control", "memory:read", "memory:write", "booking:authorize", "booking:write", "payment:write", "mobility:book"}),
    has_confirmation: bool = False,
    from_a2a: bool = False,
    registry: dict[str, Any] | None = None,
) -> tuple[bool, str | None, ToolPolicy]:
    """Evaluate RBAC, A2A allowlist, and HITL confirmation gate."""
    policy = get_tool_policy(tool_name, registry=registry)
    if policy.category == "unknown":
        return False, "unknown_tool_blocked", policy
    if from_a2a and not policy.a2a_allowed:
        return False, "a2a_policy_denied", policy
    missing = [s for s in policy.required_scopes if s not in actor_scopes]
    if missing:
        return False, f"missing_scope:{','.join(missing)}", policy
    if policy.requires_confirmation and not has_confirmation:
        return False, "confirmation_required", policy
    return True, None, policy


def build_policy_matrix(registry: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    if registry is None:
        from app.services.chitragupt_tools import TOOL_REGISTRY

        registry = TOOL_REGISTRY
    return [get_tool_policy(name, registry=registry).to_dict() for name in sorted(registry.keys())]
