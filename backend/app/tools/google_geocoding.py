"""Google Maps Geocoding API provider."""

from collections import OrderedDict
from datetime import UTC, datetime
from time import monotonic

import httpx
from pydantic import BaseModel, SecretStr

from app.schemas.route import Point
from app.tools.providers import ProviderError

GEOCODE_URL = "https://maps.googleapis.com/maps/api/geocode/json"


class GeocodingResult(BaseModel):
    address: str
    point: Point
    source: str
    retrieved_at: datetime


class GoogleGeocodingProvider:
    def __init__(
        self,
        api_key: SecretStr | None,
        ttl: int = 3600,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self.key = api_key
        self.ttl = ttl
        self.transport = transport
        self.cache: OrderedDict[str, tuple[float, GeocodingResult]] = OrderedDict()

    async def geocode(self, address: str) -> GeocodingResult:
        if self.ttl > 0 and address in self.cache:
            ts, cached = self.cache[address]
            if monotonic() - ts < self.ttl:
                return cached
        if self.key is None or not self.key.get_secret_value().strip():
            raise ProviderError("google_geocoding_unconfigured")
        async with httpx.AsyncClient(
            transport=self.transport, timeout=6.0, trust_env=False
        ) as client:
            try:
                res = await client.get(
                    GEOCODE_URL,
                    params={"address": address, "key": self.key.get_secret_value()},
                )
            except httpx.TimeoutException:
                raise ProviderError("provider_timeout") from None
            except httpx.RequestError:
                raise ProviderError("provider_unavailable") from None

        if res.status_code in (401, 403):
            raise ProviderError("provider_access_denied")
        if res.status_code == 429:
            raise ProviderError("provider_rate_limited")
        if not res.is_success:
            raise ProviderError("provider_unavailable")

        data = res.json()
        status = data.get("status") if isinstance(data, dict) else None
        if status == "REQUEST_DENIED":
            raise ProviderError("geocoding_billing_or_auth_required")
        if status == "OVER_QUERY_LIMIT":
            raise ProviderError("provider_rate_limited")
        if status == "INVALID_REQUEST":
            raise ProviderError("invalid_geocoding_request")
        results = data.get("results") if isinstance(data, dict) else None
        if not isinstance(results, list) or not results:
            raise ProviderError("address_not_found")
        loc = ((results[0].get("geometry") or {}).get("location")) or {}
        lat, lng = loc.get("lat"), loc.get("lng")
        if not isinstance(lat, (int, float)) or not isinstance(lng, (int, float)):
            raise ProviderError("invalid_provider_response")

        out = GeocodingResult(
            address=str(results[0].get("formatted_address") or address),
            point=Point(latitude=float(lat), longitude=float(lng)),
            source="google_geocoding",
            retrieved_at=datetime.now(UTC),
        )
        if self.ttl > 0:
            self.cache[address] = (monotonic(), out)
        return out
