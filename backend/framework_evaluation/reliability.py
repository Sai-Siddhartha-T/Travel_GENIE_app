from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Generic, TypeVar

T = TypeVar("T")
MAX_ATTEMPTS = 2


class ProviderRateLimitError(Exception):
    pass


def _exception_chain(exc: BaseException) -> list[BaseException]:
    chain: list[BaseException] = []
    current: BaseException | None = exc
    while current is not None and current not in chain and len(chain) < 6:
        chain.append(current)
        current = current.__cause__ or current.__context__
    return chain


def is_retryable(exc: Exception) -> bool:
    chain = _exception_chain(exc)
    if any(isinstance(item, ProviderRateLimitError) for item in chain):
        return False
    if any(
        isinstance(item, (TimeoutError, asyncio.TimeoutError))
        or isinstance(item, ConnectionError)
        or "timeout" in type(item).__name__.casefold()
        or "connection" in type(item).__name__.casefold()
        for item in chain
    ):
        return True
    statuses = []
    for item in chain:
        status = getattr(item, "status_code", None)
        if status is None:
            status = getattr(getattr(item, "response", None), "status_code", None)
        if isinstance(status, int):
            statuses.append(status)
    return any(status == 408 or 500 <= status <= 599 for status in statuses)


def _retry_after_seconds(exc: Exception) -> float | None:
    for item in _exception_chain(exc):
        response = getattr(item, "response", None)
        headers = getattr(response, "headers", None)
        if headers is None:
            headers = getattr(item, "headers", None)
        if not headers:
            continue
        value = next(
            (value for name, value in headers.items()
             if str(name).casefold() == "retry-after"),
            None,
        )
        if value is None:
            continue
        try:
            return max(0.0, float(value))
        except (TypeError, ValueError):
            try:
                retry_at = parsedate_to_datetime(str(value))
            except (TypeError, ValueError, OverflowError):
                return None
            if retry_at.tzinfo is None:
                retry_at = retry_at.replace(tzinfo=timezone.utc)
            return max(0.0, (retry_at - datetime.now(timezone.utc)).total_seconds())
    return None


async def call_with_bounded_retries(
    operation: Callable[[], Awaitable[T]],
    *,
    timeout_seconds: float,
    max_attempts: int = MAX_ATTEMPTS,
    base_delay_seconds: float = 0.1,
    max_retry_after_seconds: float = 30.0,
) -> T:
    if not 1 <= max_attempts <= MAX_ATTEMPTS:
        raise ValueError(f"max_attempts must be between 1 and {MAX_ATTEMPTS}")
    if base_delay_seconds < 0 or max_retry_after_seconds < 0:
        raise ValueError("Retry delays must be non-negative")
    for attempt in range(max_attempts):
        try:
            return await asyncio.wait_for(operation(), timeout=timeout_seconds)
        except Exception as exc:
            if attempt + 1 >= max_attempts or not is_retryable(exc):
                raise
            retry_after = _retry_after_seconds(exc)
            if retry_after is not None and retry_after > max_retry_after_seconds:
                raise
            delay = max(base_delay_seconds * (2 ** attempt), retry_after or 0.0)
            await asyncio.sleep(delay)
    raise RuntimeError("unreachable retry state")


class ToolCallGuard(Generic[T]):
    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._results: dict[str, T] = {}
        self.actual_calls = 0

    async def invoke_once(self, call_id: str, operation: Callable[[], Awaitable[T]]) -> T:
        async with self._lock:
            if call_id in self._results:
                return self._results[call_id]
            self.actual_calls += 1
            result = await operation()
            self._results[call_id] = result
            return result
