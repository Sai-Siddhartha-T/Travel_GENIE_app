"""Pluggable 'Brain & Hands' execution sandbox boundary.

Provides:
- LocalRestrictedSandbox: pure Python AST-allowlisted calculator (zero imports,
  zero file/network/OS access, zero attribute access, bounded AST nodes).
- E2BSandboxAdapter: opt-in Firecracker microVM adapter (honestly reports
  configured=False unless E2B_API_KEY and the `e2b` package are present).
- DisabledSandboxAdapter: explicit deny-all mode.
"""

from __future__ import annotations

import ast
import importlib.util
import operator
from typing import Any, Protocol

from app.core.config import settings

_BIN_OPS: dict[type[ast.operator], Any] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: lambda a, b: operator.pow(a, b) if abs(b) <= 10 else (_ for _ in ()).throw(ValueError("Exponent limit exceeded")),
}
_UNARY_OPS: dict[type[ast.unaryop], Any] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}
_SAFE_FUNCS: dict[str, Any] = {
    "min": min,
    "max": max,
    "sum": sum,
    "round": round,
    "abs": abs,
    "len": len,
}
_MAX_AST_NODES = 64
_MAX_SANDBOX_OUTPUT_CHARS = 8192


class SandboxError(RuntimeError):
    """Raised when sandbox execution is blocked or fails safely."""


class SandboxProvider(Protocol):
    def status(self) -> dict[str, Any]: ...
    def execute_safe_expression(self, expression: str, context: dict[str, Any] | None = None) -> Any: ...


def _eval_node(node: ast.AST, env: dict[str, Any]) -> Any:
    if isinstance(node, ast.Expression):
        return _eval_node(node.body, env)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float, bool, str, type(None))):
        return node.value
    if isinstance(node, ast.Name):
        if node.id in env:
            return env[node.id]
        raise SandboxError(f"Identifier '{node.id}' is not allowed in sandbox")
    if isinstance(node, ast.List):
        return [_eval_node(el, env) for el in node.elts]
    if isinstance(node, ast.Tuple):
        return tuple(_eval_node(el, env) for el in node.elts)
    if isinstance(node, ast.Dict):
        return {_eval_node(k, env): _eval_node(v, env) for k, v in zip(node.keys, node.values) if k is not None}
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
        return _BIN_OPS[type(node.op)](_eval_node(node.left, env), _eval_node(node.right, env))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        return _UNARY_OPS[type(node.op)](_eval_node(node.operand, env))
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _SAFE_FUNCS:
        if node.keywords:
            raise SandboxError("Keyword arguments are not permitted in sandbox calls")
        args = [_eval_node(a, env) for a in node.args]
        return _SAFE_FUNCS[node.func.id](*args)
    raise SandboxError(f"Disallowed AST node: {type(node).__name__}")


class LocalRestrictedSandbox:
    """In-process AST-validated numeric/collection sandbox (no imports, no I/O, no host access)."""

    def status(self) -> dict[str, Any]:
        return {
            "provider": "local_restricted",
            "configured": True,
            "isolation": "ast_allowlist_no_io",
            "network_access": False,
            "secrets_injected": False,
        }

    def execute_safe_expression(self, expression: str, context: dict[str, Any] | None = None) -> Any:
        if not expression or len(expression) > 500:
            raise SandboxError("Expression must be 1..500 characters")
        try:
            tree = ast.parse(expression, mode="eval")
        except SyntaxError as exc:
            raise SandboxError(f"Invalid expression syntax: {exc.msg}") from exc
        if sum(1 for _ in ast.walk(tree)) > _MAX_AST_NODES:
            raise SandboxError("Expression exceeds maximum AST complexity")
        safe_env = {
            k: v
            for k, v in (context or {}).items()
            if isinstance(k, str)
            and k.isidentifier()
            and not k.startswith("_")
            and isinstance(v, (int, float, bool, str, list, tuple, dict, type(None)))
        }
        result = _eval_node(tree, safe_env)
        if len(repr(result)) > _MAX_SANDBOX_OUTPUT_CHARS:
            raise SandboxError("Sandbox output exceeded maximum allowed size")
        return result


class E2BSandboxAdapter:
    """Optional E2B Firecracker microVM adapter (never fabricates live execution)."""

    def __init__(self) -> None:
        self._enabled = bool(settings.e2b_enabled)
        self._has_key = bool(settings.e2b_api_key and settings.e2b_api_key.get_secret_value().strip())
        self._has_pkg = importlib.util.find_spec("e2b") is not None

    def status(self) -> dict[str, Any]:
        configured = self._enabled and self._has_key and self._has_pkg
        state = "configured" if configured else ("disabled" if not self._enabled else "degraded")
        return {
            "provider": "e2b",
            "enabled": self._enabled,
            "state": state,
            "configured": configured,
            "key_configured": self._has_key,
            "sdk_installed": self._has_pkg,
            "timeout_seconds": settings.e2b_timeout_seconds,
            "isolation": "firecracker_microvm",
            "secrets_injected": False,
        }

    def execute_safe_expression(self, expression: str, context: dict[str, Any] | None = None) -> Any:
        if not self._enabled:
            raise SandboxError("E2B sandbox is disabled (set E2B_ENABLED=true)")
        if not (self._has_key and self._has_pkg):
            raise SandboxError("E2B sandbox is not configured (requires E2B_API_KEY and e2b package)")
        raise SandboxError("E2B remote execution requires explicit opt-in provisioning")


class DisabledSandboxAdapter:
    def status(self) -> dict[str, Any]:
        return {"provider": "disabled", "configured": False, "isolation": "none", "secrets_injected": False}

    def execute_safe_expression(self, expression: str, context: dict[str, Any] | None = None) -> Any:
        raise SandboxError("Sandbox execution is disabled by configuration")


def get_sandbox_provider() -> SandboxProvider:
    if settings.sandbox_provider == "e2b":
        return E2BSandboxAdapter()
    if settings.sandbox_provider == "disabled":
        return DisabledSandboxAdapter()
    return LocalRestrictedSandbox()
