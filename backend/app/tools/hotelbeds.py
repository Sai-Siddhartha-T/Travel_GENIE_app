"""Hotelbeds sandbox availability, using destination centres for geographic search."""
import hashlib
import hmac
import json
import time
from datetime import date
from decimal import Decimal, InvalidOperation

import httpx

from app.api.errors import AppError
from app.core.config import settings

# City centres rather than airport codes (which may serve a different city).
CENTRES = {
    "pune": (18.52, 73.86), "hyderabad": (17.39, 78.49),
    "chennai": (13.08, 80.27), "goa": (15.49, 73.83),
    "kolkata": (22.57, 88.36), "bengaluru": (12.97, 77.59),
    "mumbai": (19.08, 72.88), "delhi": (28.61, 77.21),
    "manali": (32.24, 77.19), "ahmedabad": (23.02, 72.57),
    "jaipur": (26.91, 75.79), "mysore": (12.30, 76.64),
    "pondicherry": (11.93, 79.83), "agra": (27.18, 78.01),
    "varanasi": (25.32, 82.97), "udaipur": (24.59, 73.71),
    "kochi": (9.93, 76.27), "srinagar": (34.08, 74.80),
    "shimla": (31.10, 77.17), "amritsar": (31.63, 74.87),
    "rishikesh": (30.09, 78.27), "darjeeling": (27.04, 88.26),
    "jodhpur": (26.24, 73.02),
}
ALIASES = {"mysuru": "mysore", "puducherry": "pondicherry", "bangalore": "bengaluru",
           "new delhi": "delhi", "panaji": "goa", "cochin": "kochi"}


async def search_hotels(city: str, arrival: date, departure: date, guests: int,
                        currency: str, budget: Decimal, trip_id: str = "") -> list[dict]:
    city = city.partition(",")[0].strip().casefold()
    point = CENTRES.get(ALIASES.get(city, city))
    if not point or arrival < date.today() or departure <= arrival:
        raise AppError("invalid_stay", "Choose a supported destination and future stay dates.")
    key, secret = settings.hotelbeds_hotel_api_key, settings.hotelbeds_hotel_api_secret
    if not key or not secret:
        raise AppError("supplier_configuration", "Hotelbeds sandbox credentials are missing.", 503)
    stamp = str(int(time.time()))
    signature = hashlib.sha256((key.get_secret_value() + secret.get_secret_value() + stamp).encode()).hexdigest()
    try:
        async with httpx.AsyncClient(timeout=25) as client:
            response = await client.post("https://api.test.hotelbeds.com/hotel-api/1.0/hotels",
                headers={"Api-key": key.get_secret_value(), "X-Signature": signature},
                json={"stay": {"checkIn": arrival.isoformat(), "checkOut": departure.isoformat()},
                      "occupancies": [{"rooms": 1, "adults": guests, "children": 0}],
                      "geolocation": {"latitude": point[0], "longitude": point[1], "radius": 20, "unit": "km"}})
            response.raise_for_status()
            hotels = response.json()["hotels"].get("hotels", [])
    except (httpx.HTTPError, ValueError, KeyError, AttributeError) as exc:
        raise AppError("supplier_error", "Hotelbeds could not return sandbox availability.", 502) from exc
    currencies = {hotel.get("currency") for hotel in hotels}
    exchange = {currency: Decimal(1)}
    async with httpx.AsyncClient(timeout=6) as fx:
        for source in currencies - {currency}:
            if not isinstance(source, str) or len(source) != 3 or not source.isalpha():
                continue
            try:
                response = await fx.get("https://api.frankfurter.dev/v1/latest",
                                        params={"base": source, "symbols": currency})
                response.raise_for_status()
                factor = Decimal(str(response.json()["rates"][currency]))
                if factor.is_finite() and factor > 0:
                    exchange[source] = factor
            except (httpx.HTTPError, KeyError, ValueError, InvalidOperation):
                continue
    offers = []
    for hotel in hotels:
        source = hotel.get("currency")
        cheapest = None
        for room in hotel.get("rooms", []):
            for rate in room.get("rates", []):

                try:
                    total = Decimal(str(rate.get("sellingRate") or rate.get("net")))
                    if not total.is_finite() or total <= 0:
                        continue
                    if cheapest is None or total < cheapest[0]:
                        cheapest = (total, room["name"], (rate.get("taxes") or {}).get("allIncluded") is True, rate.get("rateKey"))
                except InvalidOperation:
                    continue
        if cheapest is None:
            continue
        total, room_name, taxes_included, rate_key = cheapest
        estimate = total * exchange[source] if source in exchange else None
        if estimate is not None and estimate > budget:
            continue
        selection = {"trip": trip_id, "expires": int(time.time()) + 900, "budget": str(budget),
                     "fx": str(exchange.get(source, 0)), "currency": source, "rate_key": rate_key,
                     "hotel_code": hotel.get("code")}
        offers.append({"hotel": hotel["name"], "room": room_name, "currency": source,
                       "total": str(total), "estimate": str(estimate.quantize(Decimal("0.01"))) if estimate is not None else None,
                       "taxes_included": taxes_included, "selection": selection,
                       "signature": sign_selection(selection)})
    return sorted(offers, key=lambda offer: Decimal(offer["estimate"] or "Infinity"))[:30]


def sign_selection(data: dict) -> str:
    secret = settings.hotelbeds_hotel_api_secret
    if not secret:
        raise AppError("supplier_configuration", "Hotelbeds credentials missing.", 503)
    return hmac.new(secret.get_secret_value().encode(), json.dumps(data, sort_keys=True).encode(),
                    hashlib.sha256).hexdigest()


async def supplier_request(operation: str, payload: dict) -> dict:
    key = settings.hotelbeds_hotel_api_key.get_secret_value()
    secret = settings.hotelbeds_hotel_api_secret.get_secret_value()
    signature = hashlib.sha256((key + secret + str(int(time.time()))).encode()).hexdigest()
    try:
        async with httpx.AsyncClient(timeout=70) as client:
            response = await client.post("https://api.test.hotelbeds.com/hotel-api/1.0/" + operation,
                                         headers={"Api-key": key, "X-Signature": signature}, json=payload)
            response.raise_for_status()
            return response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise AppError("hotelbeds_unavailable", "Hotelbeds could not confirm the request.", 502) from exc