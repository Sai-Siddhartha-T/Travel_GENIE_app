"""Intercity transport provider interfaces, SerpApi Google Flights adapter, and offline mocks (Milestone 7.7)."""

from collections import OrderedDict
from datetime import UTC, date, datetime, time, timedelta
import hashlib
from time import monotonic
from typing import Protocol

import httpx
from pydantic import SecretStr

from app.core.config import settings
from app.schemas.transport import (
    BusCandidate,
    FlightCandidate,
    FlightLayover,
    TrainCandidate,
)
from app.services.opening_windows import INDIA_TZ
from app.tools.providers import ProviderError

SERPAPI_URL = "https://serpapi.com/search.json"

CITY_AIRPORT_CODES: dict[str, str] = {
    "pune": "PNQ",
    "hyderabad": "HYD",
    "chennai": "MAA",
    "goa": "GOI",
    "kolkata": "CCU",
    "bengaluru": "BLR",
    "bangalore": "BLR",
    "mumbai": "BOM",
    "delhi": "DEL",
    "new delhi": "DEL",
    "ahmedabad": "AMD",
    "jaipur": "JAI",
    "mysore": "MYQ",
    "mysuru": "MYQ",
    "pondicherry": "PNY",
    "puducherry": "PNY",
    "agra": "AGR",
    "varanasi": "VNS",
    "udaipur": "UDR",
    "kochi": "COK",
    "cochin": "COK",
    "srinagar": "SXR",
    "shimla": "SLV",
    "amritsar": "ATQ",
    "manali": "KUU",
}


class FlightProvider(Protocol):
    async def search_flights(
        self, origin: str, destination: str, travel_date: date, passengers: int
    ) -> list[FlightCandidate]: ...


class TrainProvider(Protocol):
    async def search_trains(
        self, origin: str, destination: str, travel_date: date, passengers: int
    ) -> list[TrainCandidate]: ...


class BusProvider(Protocol):
    async def search_buses(
        self, origin: str, destination: str, travel_date: date, passengers: int
    ) -> list[BusCandidate]: ...


def _resolve_iata(city_or_code: str) -> str:
    cleaned = city_or_code.strip()
    if len(cleaned) == 3 and cleaned.isalpha():
        return cleaned.upper()
    code = CITY_AIRPORT_CODES.get(cleaned.casefold())
    if code is None:
        raise ProviderError(f"airport_code_unknown:{cleaned}")
    return code


def _parse_india_datetime(raw: str | None) -> datetime | None:
    if not isinstance(raw, str) or not raw.strip():
        return None
    text = raw.strip()
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d %I:%M %p"):
            try:
                dt = datetime.strptime(text, fmt)
                break
            except ValueError:
                dt = None  # type: ignore[assignment]
        if dt is None:
            return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=INDIA_TZ)
    return dt


class SerpApiFlightsProvider:
    """Async SerpApi Google Flights adapter using SERPAPI_API_KEY."""

    def __init__(
        self,
        api_key: SecretStr | None,
        ttl: int = 0,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self.key = api_key
        self.ttl = ttl
        self.transport = transport
        self.cache: OrderedDict[str, tuple[float, list[FlightCandidate]]] = OrderedDict()

    async def _get(self, params: dict) -> dict:
        if self.key is None or not self.key.get_secret_value().strip():
            raise ProviderError("serpapi_unconfigured")
        query = {**params, "api_key": self.key.get_secret_value()}
        async with httpx.AsyncClient(
            transport=self.transport, timeout=8.0, trust_env=False
        ) as client:
            for attempt in range(2):
                try:
                    res = await client.get(SERPAPI_URL, params=query)
                except httpx.TimeoutException:
                    if attempt == 0:
                        continue
                    raise ProviderError("provider_timeout") from None
                except httpx.RequestError:
                    if attempt == 0:
                        continue
                    raise ProviderError("provider_unavailable") from None

                if res.status_code in (401, 403):
                    raise ProviderError("provider_access_denied")
                if res.status_code == 429:
                    if attempt == 0:
                        continue
                    raise ProviderError("provider_rate_limited")
                if res.status_code >= 500:
                    if attempt == 0:
                        continue
                    raise ProviderError("provider_unavailable")
                if not res.is_success:
                    raise ProviderError("invalid_provider_request")
                try:
                    data = res.json()
                except ValueError:
                    raise ProviderError("invalid_provider_response") from None
                if not isinstance(data, dict):
                    raise ProviderError("invalid_provider_response")
                return data
        raise ProviderError("provider_unavailable")

    async def search_flights(
        self, origin: str, destination: str, travel_date: date, passengers: int
    ) -> list[FlightCandidate]:
        dep_code = _resolve_iata(origin)
        arr_code = _resolve_iata(destination)
        cache_key = f"{dep_code}:{arr_code}:{travel_date.isoformat()}:{passengers}"
        if self.ttl > 0 and cache_key in self.cache:
            ts, cached = self.cache[cache_key]
            if monotonic() - ts < self.ttl:
                return cached

        data = await self._get(
            {
                "engine": "google_flights",
                "departure_id": dep_code,
                "arrival_id": arr_code,
                "outbound_date": travel_date.isoformat(),
                "type": 2,
                "adults": passengers,
                "currency": "INR",
                "gl": "in",
                "hl": "en",
            }
        )
        now = datetime.now(UTC)
        groups = [*(data.get("best_flights") or []), *(data.get("other_flights") or [])]
        candidates: list[FlightCandidate] = []
        seen: set[str] = set()
        for group in groups:
            if not isinstance(group, dict):
                continue
            legs = group.get("flights") or []
            if not isinstance(legs, list) or not legs:
                continue
            first_leg = legs[0]
            last_leg = legs[-1]
            if not isinstance(first_leg, dict) or not isinstance(last_leg, dict):
                continue
            dep_info = first_leg.get("departure_airport") or {}
            arr_info = last_leg.get("arrival_airport") or {}
            dep_dt = _parse_india_datetime(dep_info.get("time"))
            arr_dt = _parse_india_datetime(arr_info.get("time"))
            if dep_dt is None or arr_dt is None or arr_dt <= dep_dt:
                continue

            total_dur = group.get("total_duration")
            if not isinstance(total_dur, int) or total_dur <= 0:
                total_dur = max(1, int((arr_dt - dep_dt).total_seconds() // 60))

            airline = str(first_leg.get("airline") or "").strip()
            flight_num = str(first_leg.get("flight_number") or "").strip()
            if not airline or not flight_num:
                continue

            raw_price = group.get("price")
            fare_paise: int | None = None
            currency: str | None = None
            price_ver = "unavailable"
            avail = "unknown"
            if isinstance(raw_price, (int, float)) and not isinstance(raw_price, bool) and raw_price >= 0:
                fare_paise = int(round(float(raw_price) * 100))
                currency = str(group.get("currency") or "INR")
                price_ver = "provider_reported"
                avail = "available"

            layovers: list[FlightLayover] = []
            for lo in group.get("layovers") or []:
                if isinstance(lo, dict) and lo.get("id") and isinstance(lo.get("duration"), int):
                    layovers.append(
                        FlightLayover(
                            airport_code=str(lo["id"]),
                            duration_minutes=int(lo["duration"]),
                        )
                    )

            cid_seed = f"{flight_num}:{dep_dt.isoformat()}:{arr_dt.isoformat()}"
            cid = f"flt_{hashlib.sha1(cid_seed.encode('utf-8')).hexdigest()[:12]}"
            if cid in seen:
                continue
            seen.add(cid)
            candidates.append(
                FlightCandidate(
                    candidate_id=cid,
                    provider="serpapi_google_flights",
                    airline=airline,
                    flight_number=flight_num,
                    departure_airport=str(dep_info.get("id") or dep_code),
                    arrival_airport=str(arr_info.get("id") or arr_code),
                    departure_time=dep_dt,
                    arrival_time=arr_dt,
                    duration_minutes=total_dur,
                    stops=max(0, len(legs) - 1),
                    layovers=layovers,
                    fare_paise=fare_paise,
                    currency=currency,
                    baggage_info=first_leg.get("legroom"),
                    availability_status=avail,  # type: ignore[arg-type]
                    price_verification=price_ver,  # type: ignore[arg-type]
                    source="serpapi_google_flights",
                    retrieved_at=now,
                )
            )
        if self.ttl > 0:
            self.cache[cache_key] = (monotonic(), candidates)
        return candidates


class UnconfiguredTrainProvider:
    """Honest placeholder when no official public Indian Railways API is available."""

    async def search_trains(
        self, origin: str, destination: str, travel_date: date, passengers: int
    ) -> list[TrainCandidate]:
        raise ProviderError(
            "train_provider_unimplemented: Official IRCTC/CRIS APIs require commercial partner onboarding."
        )


class UnconfiguredBusProvider:
    """Honest placeholder when no public self-serve Indian bus API is available."""

    async def search_buses(
        self, origin: str, destination: str, travel_date: date, passengers: int
    ) -> list[BusCandidate]:
        raise ProviderError(
            "bus_provider_unimplemented: redBus/AbhiBus APIs require commercial B2B partner onboarding."
        )


class MockFlightProvider:
    async def search_flights(
        self, origin: str, destination: str, travel_date: date, passengers: int
    ) -> list[FlightCandidate]:
        dep_code = _resolve_iata(origin)
        arr_code = _resolve_iata(destination)
        now = datetime.now(UTC)
        dep1 = datetime.combine(travel_date, time(7, 30), tzinfo=INDIA_TZ)
        arr1 = dep1 + timedelta(minutes=75)
        return [
            FlightCandidate(
                candidate_id=f"mock_flt_{dep_code}_{arr_code}_1",
                provider="mock_transport",
                airline="IndiGo",
                flight_number="6E 412",
                departure_airport=dep_code,
                arrival_airport=arr_code,
                departure_time=dep1,
                arrival_time=arr1,
                duration_minutes=75,
                stops=0,
                fare_paise=420000 * passengers,
                currency="INR",
                availability_status="available",
                price_verification="estimated",
                source="mock_fixture",
                retrieved_at=now,
            )
        ]


_CITY_TRAIN_FIXTURES: dict[str, tuple[str, str, str]] = {
    "hyderabad": ("12701", "Hussainsagar Express", "Hyderabad Deccan"),
    "pune": ("12124", "Indrayani Superfast Express", "Pune Junction (PUNE)"),
    "chennai": ("12163", "LTT MAS Express", "Chennai Central (MAS)"),
    "goa": ("12780", "Goa Express", "Madgaon Junction (MAO)"),
    "kolkata": ("12129", "Azad Hind Express", "Howrah Junction (HWH)"),
    "bengaluru": ("11301", "Udyan Express", "KSR Bengaluru City (SBC)"),
    "bangalore": ("11301", "Udyan Express", "KSR Bengaluru City (SBC)"),
    "mumbai": ("12126", "Pragati Express", "Mumbai CSMT"),
    "bombay": ("12126", "Pragati Express", "Mumbai CSMT"),
    "delhi": ("12263", "Hazrat Nizamuddin Duronto Express", "New Delhi Railway Station (NDLS)"),
    "new delhi": ("12263", "Hazrat Nizamuddin Duronto Express", "New Delhi Railway Station (NDLS)"),
    "manali": ("22685", "Chandigarh Sampark Kranti Express", "Chandigarh Junction (CDG, Manali Railhead)"),
    "ahmedabad": ("12298", "Pune - Ahmedabad Duronto Express", "Ahmedabad Junction (ADI)"),
    "jaipur": ("12939", "Pune - Jaipur Superfast Express", "Jaipur Junction (JP)"),
    "mysore": ("16209", "Ajmer - Mysuru Express", "Mysore Junction (MYS)"),
    "mysuru": ("16209", "Ajmer - Mysuru Express", "Mysore Junction (MYS)"),
    "pondicherry": ("11005", "Dadar - Puducherry Express", "Puducherry Railway Station (PDY)"),
    "puducherry": ("11005", "Dadar - Puducherry Express", "Puducherry Railway Station (PDY)"),
    "agra": ("12779", "Goa Express", "Agra Cantt (AGC)"),
    "varanasi": ("22131", "Pune - Banaras Express", "Varanasi Junction (BSB)"),
    "udaipur": ("19668", "Udaipur City Humsafar Express", "Udaipur City (UDZ)"),
    "kochi": ("22150", "Pune - Ernakulam SF Express", "Ernakulam Junction (ERS)"),
    "cochin": ("22150", "Pune - Ernakulam SF Express", "Ernakulam Junction (ERS)"),
    "srinagar": ("11077", "Jhelum Express", "Jammu Tawi / Srinagar Rail Link (SINA)"),
    "shimla": ("22685", "Chandigarh - Kalka Himalayan Link", "Kalka / Shimla Railway Station (SML)"),
    "amritsar": ("11077", "Jhelum Express", "Amritsar Junction (ASR)"),
}

_CITY_BUS_FIXTURES: dict[str, tuple[str, str, str]] = {
    "hyderabad": ("Orange Tours", "OT-901", "Hyderabad MGBS"),
    "pune": ("MSRTC Shivneri", "SN-101", "Pune Swargate Bus Terminal"),
    "chennai": ("KPN Travels", "KPN-401", "Chennai CMBT Koyambedu"),
    "goa": ("Paulo Travels", "PT-205", "Panaji KTC Bus Stand"),
    "kolkata": ("Shyamoli Paribahan", "SP-310", "Kolkata Esplanade Bus Terminus"),
    "bengaluru": ("VRL Travels", "VRL-502", "Bengaluru Majestic Bus Station"),
    "bangalore": ("VRL Travels", "VRL-502", "Bengaluru Majestic Bus Station"),
    "mumbai": ("MSRTC Shivneri", "SN-108", "Mumbai Central Bus Depot"),
    "bombay": ("MSRTC Shivneri", "SN-108", "Mumbai Central Bus Depot"),
    "delhi": ("IntrCity SmartBus", "IC-712", "Delhi ISBT Kashmere Gate"),
    "new delhi": ("IntrCity SmartBus", "IC-712", "Delhi ISBT Kashmere Gate"),
    "manali": ("HRTC Himsuta", "HR-804", "Manali ISBT"),
    "ahmedabad": ("GSRTC Volvo", "GS-615", "Ahmedabad Geeta Mandir Bus Station"),
    "jaipur": ("RSRTC Goldline", "RS-309", "Jaipur Sindhi Camp ISBT"),
    "mysore": ("KSRTC Airavat", "KA-418", "Mysore Sub-Urban KSRTC Bus Stand"),
    "mysuru": ("KSRTC Airavat", "KA-418", "Mysore Sub-Urban KSRTC Bus Stand"),
    "pondicherry": ("PRTC Intercity", "PR-214", "Puducherry New Bus Stand"),
    "puducherry": ("PRTC Intercity", "PR-214", "Puducherry New Bus Stand"),
    "agra": ("UPSRTC Janrath", "UP-511", "Agra ISBT NH-19"),
    "varanasi": ("UPSRTC Shatabdi", "UP-622", "Varanasi Cantt Bus Station"),
    "udaipur": ("RSRTC Deluxe", "RS-731", "Udaipur Central Bus Stand (Udai Pole)"),
    "kochi": ("KSRTC Swift", "KS-840", "Kochi Vyttila Mobility Hub"),
    "cochin": ("KSRTC Swift", "KS-840", "Kochi Vyttila Mobility Hub"),
    "srinagar": ("JKRTC Deluxe", "JK-905", "Srinagar TRC Bus Stand"),
    "shimla": ("HRTC Himsuta", "HR-912", "Shimla ISBT Tutikandi"),
    "amritsar": ("Punjab Roadways Volvo", "PB-703", "Amritsar ISBT"),
}


class MockTrainProvider:
    async def search_trains(
        self, origin: str, destination: str, travel_date: date, passengers: int
    ) -> list[TrainCandidate]:
        now = datetime.now(UTC)
        dep = datetime.combine(travel_date, time(21, 15), tzinfo=INDIA_TZ)
        arr = dep + timedelta(hours=9, minutes=30)
        origin_clean = origin.strip()
        dest_clean = destination.strip()
        dest_key = " ".join(dest_clean.casefold().split())
        if dest_key == "hyderabad":
            train_number, train_name, arrival_station = (
                "12701",
                "Hussainsagar Express",
                f"{dest_clean} Deccan",
            )
        else:
            train_number, train_name, arrival_station = _CITY_TRAIN_FIXTURES.get(
                dest_key,
                (
                    "12001",
                    f"{origin_clean} - {dest_clean} Express",
                    f"{dest_clean} Central",
                ),
            )
        return [
            TrainCandidate(
                candidate_id=f"mock_trn_{origin_clean[:3].upper()}_{dest_clean[:3].upper()}_1",
                provider="mock_transport",
                train_number=train_number,
                train_name=train_name,
                departure_station=f"{origin_clean} Junction",
                arrival_station=arrival_station,
                departure_time=dep,
                arrival_time=arr,
                duration_minutes=570,
                available_classes=["SL", "3A", "2A"],
                fare_paise=95000 * passengers,
                currency="INR",
                availability_status="available",
                price_verification="estimated",
                source="mock_fixture",
                retrieved_at=now,
            )
        ]


class MockBusProvider:
    async def search_buses(
        self, origin: str, destination: str, travel_date: date, passengers: int
    ) -> list[BusCandidate]:
        now = datetime.now(UTC)
        dep = datetime.combine(travel_date, time(22, 0), tzinfo=INDIA_TZ)
        arr = dep + timedelta(hours=10)
        origin_clean = origin.strip()
        dest_clean = destination.strip()
        dest_key = " ".join(dest_clean.casefold().split())
        if dest_key == "hyderabad":
            operator, service_id, arrival_terminal = (
                "Orange Tours",
                "OT-901",
                f"{dest_clean} MGBS",
            )
        else:
            operator, service_id, arrival_terminal = _CITY_BUS_FIXTURES.get(
                dest_key,
                (
                    "Intercity Express Travels",
                    "IE-101",
                    f"{dest_clean} Intercity Bus Terminus",
                ),
            )
        return [
            BusCandidate(
                candidate_id=f"mock_bus_{origin_clean[:3].upper()}_{dest_clean[:3].upper()}_1",
                provider="mock_transport",
                operator=operator,
                service_id=service_id,
                departure_terminal=f"{origin_clean} Bus Terminal",
                arrival_terminal=arrival_terminal,
                departure_time=dep,
                arrival_time=arr,
                duration_minutes=600,
                seat_class="AC Sleeper",
                fare_paise=110000 * passengers,
                currency="INR",
                availability_status="available",
                price_verification="estimated",
                source="mock_fixture",
                retrieved_at=now,
            )
        ]


def get_flight_provider() -> FlightProvider:
    if settings.transport_provider == "live" or (
        settings.environment != "test"
        and settings.serpapi_api_key is not None
        and bool(settings.serpapi_api_key.get_secret_value().strip())
    ):
        return SerpApiFlightsProvider(settings.serpapi_api_key, settings.places_cache_ttl_seconds)
    return MockFlightProvider()


def get_train_provider() -> TrainProvider:
    if settings.transport_provider == "live":
        return UnconfiguredTrainProvider()
    return MockTrainProvider()


def get_bus_provider() -> BusProvider:
    if settings.transport_provider == "live":
        return UnconfiguredBusProvider()
    return MockBusProvider()
