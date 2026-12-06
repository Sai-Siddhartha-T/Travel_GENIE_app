"""Typed Razorpay Test-Mode HTTP adapter (Milestone 8.1)."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import hmac
from typing import Any

import httpx

from app.core.config import settings

SUPPORTED_RAZORPAY_CURRENCIES = frozenset({"INR"})
MIN_AMOUNT_PAISE = 100  # Razorpay minimum order/payment amount in INR is 100 paise (1 INR)


class RazorpayError(Exception):
    """Normalized Razorpay adapter error."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        status_code: int = 502,
        retryable: bool = False,
        is_timeout: bool = False,
        is_rate_limit: bool = False,
        is_auth_error: bool = False,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.retryable = retryable
        self.is_timeout = is_timeout
        self.is_rate_limit = is_rate_limit
        self.is_auth_error = is_auth_error


@dataclass(slots=True, frozen=True)
class RazorpayConfig:
    """Validated Razorpay runtime configuration (Test Mode enforced by default)."""

    mode: str
    key_id: str
    key_secret: str
    webhook_secret: str | None
    base_url: str
    timeout_seconds: float


def load_razorpay_config(
    *,
    mode: str | None = None,
    allow_live_mode: bool | None = None,
    key_id: str | None = None,
    key_secret: str | None = None,
    webhook_secret: str | None = None,
    base_url: str | None = None,
    timeout_seconds: float | None = None,
) -> RazorpayConfig:
    """Load and validate Razorpay config, enforcing Test Mode unless explicitly opted in."""
    eff_mode = (mode if mode is not None else settings.razorpay_mode).strip().lower()
    eff_allow_live = (
        allow_live_mode if allow_live_mode is not None else settings.razorpay_allow_live_mode
    )

    if eff_mode != "test" and not eff_allow_live:
        raise RazorpayError(
            "live_mode_blocked",
            "Razorpay Live Mode is disabled; Test Mode is required.",
            status_code=403,
        )

    eff_key_id = (key_id if key_id is not None else (settings.razorpay_key_id or "")).strip()
    eff_key_secret = (
        key_secret
        if key_secret is not None
        else (
            settings.razorpay_key_secret.get_secret_value()
            if settings.razorpay_key_secret
            else ""
        )
    ).strip()
    eff_wh_secret = (
        webhook_secret
        if webhook_secret is not None
        else (
            settings.razorpay_webhook_secret.get_secret_value()
            if settings.razorpay_webhook_secret
            else None
        )
    )
    if eff_wh_secret is not None:
        eff_wh_secret = eff_wh_secret.strip() or None

    if not eff_key_id or not eff_key_secret:
        raise RazorpayError(
            "missing_razorpay_credentials",
            "RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET must be configured.",
            status_code=503,
            is_auth_error=True,
        )

    if eff_mode == "test" and not eff_key_id.startswith("rzp_test_"):
        raise RazorpayError(
            "invalid_test_key_prefix",
            "Test Mode requires a Razorpay key_id starting with 'rzp_test_'.",
            status_code=400,
            is_auth_error=True,
        )

    return RazorpayConfig(
        mode=eff_mode,
        key_id=eff_key_id,
        key_secret=eff_key_secret,
        webhook_secret=eff_wh_secret,
        base_url=(base_url or settings.razorpay_base_url).rstrip("/"),
        timeout_seconds=timeout_seconds or settings.razorpay_timeout_seconds,
    )


def validate_currency_and_amount(currency: str, amount_paise: int) -> None:
    """Validate currency and integer minor-unit amount for Razorpay orders/refunds."""
    if not isinstance(amount_paise, int) or isinstance(amount_paise, bool):
        raise RazorpayError(
            "invalid_amount",
            "Amount must be an integer in minor units (paise).",
            status_code=400,
        )
    if currency not in SUPPORTED_RAZORPAY_CURRENCIES:
        raise RazorpayError(
            "unsupported_currency",
            f"Unsupported Razorpay currency '{currency}'. Supported: {sorted(SUPPORTED_RAZORPAY_CURRENCIES)}",
            status_code=400,
        )
    if amount_paise < MIN_AMOUNT_PAISE:
        raise RazorpayError(
            "invalid_amount",
            f"Amount must be at least {MIN_AMOUNT_PAISE} paise for {currency}.",
            status_code=400,
        )


def verify_razorpay_checkout_signature(
    *,
    order_id: str,
    payment_id: str,
    signature: str,
    key_secret: str,
) -> bool:
    """Verify Razorpay Checkout payment signature: HMAC-SHA256(key_secret, f'{order_id}|{payment_id}')."""
    if not order_id or not payment_id or not signature or not key_secret:
        return False
    payload = f"{order_id}|{payment_id}".encode("utf-8")
    expected = hmac.new(key_secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature.strip())


class RazorpayClient:
    """Async Razorpay REST API v1 client with bounded timeouts and normalized errors."""

    def __init__(
        self,
        config: RazorpayConfig,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        max_safe_retries: int = 1,
    ) -> None:
        self.config = config
        self._transport = transport
        self._max_safe_retries = max(0, max_safe_retries)

    def _build_client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=self.config.base_url,
            auth=(self.config.key_id, self.config.key_secret),
            timeout=httpx.Timeout(self.config.timeout_seconds),
            headers={"Content-Type": "application/json"},
            transport=self._transport,
        )

    async def _request(
        self,
        method: str,
        path: str,
        *,
        json_body: dict[str, Any] | None = None,
        idempotent_retry: bool = False,
    ) -> dict[str, Any]:
        attempts = 1 + (self._max_safe_retries if idempotent_retry else 0)
        last_exc: RazorpayError | None = None

        for attempt in range(attempts):
            try:
                async with self._build_client() as client:
                    resp = await client.request(method, path, json=json_body)
            except httpx.TimeoutException as exc:
                last_exc = RazorpayError(
                    "razorpay_timeout",
                    f"Razorpay request timed out: {method} {path}",
                    status_code=504,
                    retryable=idempotent_retry,
                    is_timeout=True,
                )
                if idempotent_retry and attempt + 1 < attempts:
                    continue
                raise last_exc from exc
            except httpx.HTTPError as exc:
                last_exc = RazorpayError(
                    "razorpay_network_error",
                    f"Razorpay network error: {exc.__class__.__name__}",
                    status_code=502,
                    retryable=True,
                )
                if idempotent_retry and attempt + 1 < attempts:
                    continue
                raise last_exc from exc

            if 200 <= resp.status_code < 300:
                data = resp.json()
                return data if isinstance(data, dict) else {"items": data}

            err_code, err_desc = _extract_razorpay_error(resp)
            if resp.status_code in (401, 403):
                raise RazorpayError(
                    "razorpay_auth_error",
                    err_desc or "Razorpay authentication failed",
                    status_code=502,
                    is_auth_error=True,
                )
            if resp.status_code == 429:
                last_exc = RazorpayError(
                    "razorpay_rate_limited",
                    err_desc or "Razorpay rate limit exceeded",
                    status_code=429,
                    retryable=True,
                    is_rate_limit=True,
                )
                if idempotent_retry and attempt + 1 < attempts:
                    continue
                raise last_exc
            if 400 <= resp.status_code < 500:
                raise RazorpayError(
                    err_code or "razorpay_invalid_request",
                    err_desc or f"Razorpay rejected request ({resp.status_code})",
                    status_code=400,
                )
            last_exc = RazorpayError(
                "razorpay_server_error",
                err_desc or f"Razorpay server error ({resp.status_code})",
                status_code=502,
                retryable=True,
            )
            if idempotent_retry and attempt + 1 < attempts:
                continue
            raise last_exc

        assert last_exc is not None
        raise last_exc

    async def create_order(
        self,
        *,
        amount_paise: int,
        currency: str,
        receipt: str,
        notes: dict[str, str] | None = None,
        payment_capture: int = 1,
    ) -> dict[str, Any]:
        validate_currency_and_amount(currency, amount_paise)
        payload: dict[str, Any] = {
            "amount": amount_paise,
            "currency": currency,
            "receipt": receipt[:40],
            "payment_capture": payment_capture,
        }
        if notes:
            payload["notes"] = notes
        return await self._request("POST", "/orders", json_body=payload, idempotent_retry=False)

    async def fetch_order(self, order_id: str) -> dict[str, Any]:
        return await self._request("GET", f"/orders/{order_id}", idempotent_retry=True)

    async def fetch_order_payments(self, order_id: str) -> list[dict[str, Any]]:
        data = await self._request("GET", f"/orders/{order_id}/payments", idempotent_retry=True)
        items = data.get("items")
        return list(items) if isinstance(items, list) else []

    async def fetch_payment(self, payment_id: str) -> dict[str, Any]:
        return await self._request("GET", f"/payments/{payment_id}", idempotent_retry=True)

    def verify_checkout_signature(
        self,
        *,
        order_id: str,
        payment_id: str,
        signature: str,
    ) -> bool:
        return verify_razorpay_checkout_signature(
            order_id=order_id,
            payment_id=payment_id,
            signature=signature,
            key_secret=self.config.key_secret,
        )

    async def create_refund(
        self,
        *,
        payment_id: str,
        amount_paise: int | None = None,
        speed: str = "normal",
        receipt: str | None = None,
        notes: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {"speed": speed}
        if amount_paise is not None:
            validate_currency_and_amount("INR", amount_paise)
            payload["amount"] = amount_paise
        if receipt:
            payload["receipt"] = receipt[:40]
        if notes:
            payload["notes"] = notes
        # Never blindly retry refund POST on timeout: outcome is uncertain and must be reconciled.
        return await self._request(
            "POST", f"/payments/{payment_id}/refund", json_body=payload, idempotent_retry=False
        )

    async def fetch_refund(self, refund_id: str) -> dict[str, Any]:
        return await self._request("GET", f"/refunds/{refund_id}", idempotent_retry=True)


def _extract_razorpay_error(resp: httpx.Response) -> tuple[str | None, str | None]:
    try:
        body = resp.json()
        err = body.get("error") if isinstance(body, dict) else None
        if isinstance(err, dict):
            return err.get("code"), err.get("description")
    except Exception:  # noqa: BLE001
        pass
    return None, None
