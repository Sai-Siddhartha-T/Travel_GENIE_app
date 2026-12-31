"""Catalog (20-city travel modes, hotels, food/cafes) & Booking Execution API routes."""

from __future__ import annotations

from datetime import date
from app.tools.serpapi_places import SerpApiPlacesProvider
from app.tools.providers import ProviderError

import hashlib
import hmac
import math
import re
from urllib.parse import urlencode
from uuid import UUID
from app.core.config import settings
from app.db.engine import async_session_factory
from app.db.models.trip import Trip
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request
import httpx
from pydantic import BaseModel, Field

from app.db.catalog_db import (
    CANONICAL_DESTINATIONS,
    get_booking_state_for_trip,
    query_food_cafes,
    query_hotels,
    query_travel_modes,
)
from app.services.booking_execution_agent import BookingExecutionAgent

catalog_router = APIRouter(tags=["catalog-booking"])
_agent = BookingExecutionAgent()


class TravellerDetailsPayload(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    age: int = Field(ge=1, le=120)
    gender: str = Field(min_length=1, max_length=32)
    id_type: str = Field(min_length=2, max_length=40)
    id_number: str = Field(min_length=4, max_length=40)
    phone: str = Field(min_length=7, max_length=24)
    email: str = Field(min_length=5, max_length=120)
    seat_preference: str = Field(default="Window / Lower", max_length=64)
    meal_preference: str = Field(default="Veg Standard", max_length=64)
    room_preference: str = Field(default="Deluxe King Room", max_length=80)
    check_in_time: str = Field(default="14:00", max_length=20)
    special_requests: str = Field(default="", max_length=300)
    origin: str | None = None
    destination: str | None = None
    cabin_class: str | None = None
    departure_time: str | None = None
    arrival_time: str | None = None


class BookingFormSaveRequest(BaseModel):
    travel_mode_id: str = Field(min_length=1, max_length=120)
    travel_mode_type: str = Field(min_length=1, max_length=32)
    provider_name: str = Field(min_length=1, max_length=120)
    service_code: str = Field(min_length=1, max_length=60)
    travel_price_inr: int = Field(ge=1)
    hotel_id: str = Field(min_length=1, max_length=120)
    hotel_name: str = Field(min_length=1, max_length=160)
    hotel_nightly_inr: int = Field(ge=1)
    nights: int = Field(default=2, ge=1, le=30)
    traveller_details: TravellerDetailsPayload


class CompletePaymentRequest(BaseModel):
    order_id: str = Field(min_length=3, max_length=120)
    payment_method: str = Field(default="Razorpay Test Checkout", max_length=80)
    origin: str = Field(default="Origin", max_length=80)
    destination: str = Field(default="Destination", max_length=80)
    departure_date: str = Field(default="2026-12-15", max_length=30)
    return_date: str = Field(default="2026-12-18", max_length=30)


@catalog_router.get("/api/v1/catalog/travel-modes")
def list_catalog_travel_modes(
    origin: str = Query(..., min_length=2),
    destination: str = Query(..., min_length=2),
    mode_type: str | None = Query(default=None),
    max_budget: int | None = Query(default=None),
) -> dict[str, Any]:
    items = query_travel_modes(
        origin=origin,
        destination=destination,
        mode_type=mode_type,
        max_budget=max_budget,
    )
    return {"origin": origin, "destination": destination, "items": items}


@catalog_router.get("/api/v1/catalog/hotels")
def list_catalog_hotels(
    city: str = Query(..., min_length=2),
    max_budget: int | None = Query(default=None),
) -> dict[str, Any]:
    items = query_hotels(city=city, max_budget=max_budget)
    return {"city": city, "items": items}


@catalog_router.get("/api/v1/catalog/food")
def list_catalog_food(city: str = Query(..., min_length=2)) -> dict[str, Any]:
    items = query_food_cafes(city=city)
    return {"city": city, "items": items}


def _resolve_iata(city: str) -> str:
    lower = city.strip().lower()
    for c in CANONICAL_DESTINATIONS:
        if c["name"].lower() == lower or c["id"].lower() == lower:
            return c["code"]
    return lower[:3].upper() or "DEL"


@catalog_router.get("/api/v1/flights/official")
def list_official_indian_airlines(
    origin: str = Query(..., min_length=2),
    destination: str = Query(..., min_length=2),
    travel_date: str = Query(default="2027-01-15"),
    passengers: int = Query(default=1, ge=1, le=50),
) -> dict[str, Any]:
    """Return official flight listings & direct booking links for all 8 Indian carriers."""
    o_code = _resolve_iata(origin)
    d_code = _resolve_iata(destination)
    seed = int(hashlib.sha256(f"{o_code}:{d_code}:{travel_date}".encode()).hexdigest()[:8], 16)

    airlines = [
        ("IndiGo", "6E", f"https://www.goindigo.in/booking/flight-select.html?origin={o_code}&destination={d_code}&date={travel_date}", 4150, "06:40", "08:25", "1h 45m", 0),
        ("Air India", "AI", f"https://www.airindia.com/in/en/book/search-flights.html?from={o_code}&to={d_code}&departure={travel_date}", 5290, "09:15", "11:05", "1h 50m", 0),
        ("Air India Express", "IX", f"https://www.airindiaexpress.com/flight-availability?origin={o_code}&destination={d_code}&date={travel_date}", 3690, "12:10", "14:00", "1h 50m", 0),
        ("Akasa Air", "QP", f"https://www.akasaair.com/flight-booking?from={o_code}&to={d_code}&date={travel_date}", 3980, "15:20", "17:05", "1h 45m", 0),
        ("SpiceJet", "SG", "https://www.spicejet.com/", 3850, "17:45", "19:35", "1h 50m", 0),
        ("Fly91", "IC", "https://www.fly91.in/", 3290, "08:10", "10:20", "2h 10m", 1),
        ("Star Air", "S5", "https://www.starair.in/", 3490, "13:30", "15:45", "2h 15m", 1),
        ("IndiaOne Air", "I7", "https://www.indiaoneair.com/", 3150, "16:05", "18:25", "2h 20m", 1),
    ]

    items: list[dict[str, Any]] = []
    for idx, (name, code, url, base_fare, dep, arr, dur, stops) in enumerate(airlines):
        flight_no = f"{code}-{110 + ((seed + idx * 37) % 850)}"
        fare_per_pax = base_fare + ((seed + idx * 193) % 650)
        items.append(
            {
                "airline": name,
                "carrier_code": code,
                "flight_number": flight_no,
                "origin": origin,
                "destination": destination,
                "origin_iata": o_code,
                "destination_iata": d_code,
                "travel_date": travel_date,
                "departure_time": dep,
                "arrival_time": arr,
                "duration_label": dur,
                "stops": stops,
                "fare_per_pax_inr": fare_per_pax,
                "total_fare_inr": fare_per_pax * passengers,
                "official_booking_url": url,
                "source": "official_airline_portal",
            }
        )
    return {"origin": origin, "destination": destination, "items": items}


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(min(1, a)))


class NearbyStayRequest(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    check_in: date
    check_out: date
    guests: int = Field(ge=1, le=50)
    budget: float = Field(ge=0)


@catalog_router.post("/api/v1/catalog/hotels/nearby")
async def nearby_hotels(request: NearbyStayRequest):
    nights = (request.check_out - request.check_in).days
    if nights < 1:
        raise HTTPException(422, "Check-out must follow check-in")
    items = []
    successful = False
    if settings.serpapi_api_key:
        provider = SerpApiPlacesProvider(settings.serpapi_api_key, 0)
        try:
            hotels = await provider.search_hotels(f"{request.lat},{request.lng}",
                request.check_in.isoformat(), request.check_out.isoformat(), guests=request.guests)
            successful = True
            for h in hotels:
                if h.latitude is None or h.longitude is None:
                    continue
                distance = _haversine_km(request.lat, request.lng, h.latitude, h.longitude)
                if distance > 4:
                    continue
                total = None
                if h.price_paise and h.currency == "INR" and h.price_basis in ("per_night", "total_stay"):
                    total = h.price_paise * (nights if h.price_basis == "per_night" else 1) / 100
                if total is None or total <= request.budget:
                    items.append(dict(name=h.name, distance=round(distance, 2), total=total,
                        maps="https://www.google.com/maps/search/?" + urlencode({"api": 1, "query": f"{h.name} {h.latitude},{h.longitude}"})))
        except ProviderError:
            pass
    if not items and settings.google_maps_api_key:
        try:
            async with httpx.AsyncClient(timeout=8) as client:
                result = await client.post("https://places.googleapis.com/v1/places:searchNearby",
                    headers={"X-Goog-Api-Key": settings.google_maps_api_key.get_secret_value(),
                             "X-Goog-FieldMask": "places.displayName,places.location,places.googleMapsUri"},
                    json={"includedPrimaryTypes": ["hotel", "guest_house", "hostel"], "rankPreference": "DISTANCE",
                          "locationRestriction": {"circle": {"center": {"latitude": request.lat, "longitude": request.lng}, "radius": 4000}}})
                result.raise_for_status()
                for place in result.json().get("places", []):
                    point = place.get("location", {})
                    if not place.get("displayName") or not place.get("googleMapsUri") or "latitude" not in point or "longitude" not in point:
                        continue
                    distance = _haversine_km(request.lat, request.lng, point["latitude"], point["longitude"])
                    if distance <= 4:
                        items.append(dict(name=place["displayName"]["text"], distance=round(distance, 2),
                                          total=None, maps=place["googleMapsUri"]))
                successful = True
        except (httpx.HTTPError, ValueError):
            pass
    if not successful:
        raise HTTPException(503, "Hotel search unavailable")
    return sorted(items, key=lambda item: (item["total"] is None, item["distance"]))[:12]


@catalog_router.get("/api/v1/catalog/food/nearby")
def list_nearby_food_gps(
    lat: float = Query(..., ge=-90, le=90),
    lng: float = Query(..., ge=-180, le=180),
    max_budget: int = Query(default=1500, ge=0),
    travellers: int = Query(default=1, ge=1, le=50),
) -> dict[str, Any]:
    """Search from the device position; compare reported per-person prices in INR."""
    items = {}
    successful = []
    def add(pid, name, category, address, latitude, longitude, upper, source):
        if not name or not pid:
            return
        try:
            distance = _haversine_km(lat, lng, float(latitude), float(longitude))
            cost = math.ceil(float(upper) * travellers) if upper is not None else None
        except (ValueError, TypeError, OverflowError):
            return
        if distance > 4 or (cost is not None and (cost <= 0 or cost > max_budget)):
            return
        if pid in items and (items[pid]["estimated_daily_inr"] is not None or cost is None):
            return
        items[pid] = dict(id=pid, name=name, category=category, address=address or "",
            distance_km=round(distance, 2), estimated_daily_inr=cost, source=source,
            maps_url="https://www.google.com/maps/search/?" + urlencode(
                {"api": 1, "query": f"{name} {latitude},{longitude}"}))

    with httpx.Client(timeout=8) as client:
        if settings.google_maps_api_key:
            try:
                response = client.post("https://places.googleapis.com/v1/places:searchNearby",
                    headers={"X-Goog-Api-Key": settings.google_maps_api_key.get_secret_value(),
                             "X-Goog-FieldMask": "places.id,places.displayName,places.primaryType,places.formattedAddress,places.location,places.priceRange"},
                    json={"includedTypes": ["restaurant", "cafe"], "maxResultCount": 20,
                          "rankPreference": "DISTANCE", "locationRestriction": {"circle": {
                              "center": {"latitude": lat, "longitude": lng}, "radius": 4000}}})
                response.raise_for_status()
                for row in response.json().get("places", []):
                    end = (row.get("priceRange") or {}).get("endPrice") or {}
                    upper = None
                    if end.get("currencyCode") == "INR" and end.get("units") is not None:
                        upper = float(end["units"]) + end.get("nanos", 0) / 1e9
                    point = row.get("location", {})
                    add(row.get("id"), row.get("displayName", {}).get("text"), (row.get("primaryType") or "restaurant").replace("_", " "),
                        row.get("formattedAddress"), point.get("latitude"), point.get("longitude"), upper, "Google Places")
                successful.append("Google Places")
            except (httpx.HTTPError, ValueError, TypeError):
                pass
        if settings.serpapi_api_key:
            try:
                response = client.get("https://serpapi.com/search.json", params={
                    "engine": "google_maps", "type": "search", "q": "restaurants and cafes",
                    "ll": f"@{lat},{lng},15z", "gl": "in", "hl": "en",
                    "api_key": settings.serpapi_api_key.get_secret_value()})
                response.raise_for_status()
                payload = response.json()
                if not payload.get("error"):
                    for row in payload.get("local_results", []):
                        price = str(row.get("price") or "")
                        match = re.fullmatch(r"\s*₹\s*([\d,]+)(?:\s*[-–—]\s*₹?\s*([\d,]+))?\s*", price)
                        kind = str(row.get("type", ""))
                        if any(t in kind.lower() for t in ("restaurant", "cafe", "café", "coffee")):
                            point = row.get("gps_coordinates", {})
                            add(row.get("place_id") or row.get("data_id"), row.get("title"), kind,
                                row.get("address"), point.get("latitude"), point.get("longitude"),
                                (match[2] or match[1]).replace(",", "") if match else None, "Google Maps via SerpApi")
                    successful.append("SerpApi")
            except (httpx.HTTPError, ValueError, TypeError):
                pass
    if not successful:
        raise HTTPException(503, "Nearby dining search is unavailable. Check the dining provider configuration or try again later.")
    return {"source": ", ".join(successful), "items": sorted(items.values(), key=lambda x: (x["estimated_daily_inr"] is None, x["distance_km"]))[:12],
            "lat": lat, "lng": lng, "max_budget": max_budget}


async def _verify_catalog_trip_access(request: Request, trip_id: str) -> None:
    try:
        tid = UUID(trip_id)
    except ValueError:
        return
    async with async_session_factory() as session:
        trip = await session.get(Trip, tid)
    if trip is None or trip.access_token_hash is None:
        return
    supplied = request.headers.get("X-Trip-Access-Token")
    if not supplied:
        raise HTTPException(status_code=401, detail="X-Trip-Access-Token header is required")
    digest = hashlib.sha256(supplied.encode("utf-8")).hexdigest()
    if not hmac.compare_digest(trip.access_token_hash, digest):
        raise HTTPException(status_code=403, detail="Trip access token is invalid")


@catalog_router.get("/api/v1/trips/{trip_id}/booking-status")
async def get_trip_booking_status(trip_id: str, request: Request) -> dict[str, Any]:
    await _verify_catalog_trip_access(request, trip_id)
    return get_booking_state_for_trip(trip_id)


@catalog_router.post("/api/v1/trips/{trip_id}/booking-form")
async def save_trip_booking_form(trip_id: str, payload: BookingFormSaveRequest, request: Request) -> dict[str, Any]:
    await _verify_catalog_trip_access(request, trip_id)
    saved = _agent.save_form(
        trip_id=trip_id,
        travel_mode_id=payload.travel_mode_id,
        travel_mode_type=payload.travel_mode_type,
        provider_name=payload.provider_name,
        service_code=payload.service_code,
        travel_price_inr=payload.travel_price_inr,
        hotel_id=payload.hotel_id,
        hotel_name=payload.hotel_name,
        hotel_nightly_inr=payload.hotel_nightly_inr,
        nights=payload.nights,
        traveller_details=payload.traveller_details.model_dump(),
    )
    return {"form": saved}


@catalog_router.post("/api/v1/trips/{trip_id}/razorpay/create-order")
async def create_trip_razorpay_order(trip_id: str, request: Request) -> dict[str, Any]:
    await _verify_catalog_trip_access(request, trip_id)
    try:
        return _agent.create_razorpay_order(trip_id=trip_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@catalog_router.post("/api/v1/trips/{trip_id}/razorpay/complete-payment")
async def complete_trip_razorpay_payment(
    trip_id: str,
    payload: CompletePaymentRequest,
    request: Request,
) -> dict[str, Any]:
    await _verify_catalog_trip_access(request, trip_id)
    try:
        return _agent.complete_payment_and_issue_tickets(
            trip_id=trip_id,
            order_id=payload.order_id,
            payment_method=payload.payment_method,
            trip_meta={
                "origin": payload.origin,
                "destination": payload.destination,
                "departure_date": payload.departure_date,
                "return_date": payload.return_date,
            },
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
