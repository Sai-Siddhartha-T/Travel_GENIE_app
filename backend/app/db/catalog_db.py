"""Separate PostgreSQL catalog & booking database with pgvector support for canonical Indian destinations (registry holds 50)."""

from __future__ import annotations

import hashlib
import json
import math
import threading
from typing import Any
from uuid import uuid4

import psycopg
from psycopg.rows import dict_row

from app.core.config import settings

try:
    from pgvector.psycopg import register_vector  # type: ignore[import-untyped]
except Exception:  # pragma: no cover - optional runtime helper
    register_vector = None

_INIT_LOCK = threading.Lock()
_INITIALIZED = False
_HAS_PGVECTOR = False

from app.db.catalog_seed_data import (
    BUS_IMAGES,
    CANONICAL_DESTINATIONS,
    CITY_FOOD_CURATED,
    FLIGHT_IMAGES,
    FOOD_IMAGES,
    HOTEL_IMAGES,
    HOTEL_TIER_SPECS,
    RAIL_IMAGES,
    TWENTY_CITIES,
)

def _raw_catalog_dsn() -> str:
    secret_url = settings.catalog_database_url
    url = secret_url.get_secret_value().strip() if secret_url else ""
    if not url:
        raise RuntimeError(
            "CATALOG_DATABASE_URL is not configured. Set it in your private .env file "
            "(no hardcoded password default is permitted)."
        )
    return url.replace("postgresql+psycopg://", "postgresql://")


def compute_catalog_embedding(*parts: str, numeric_price: float = 0.0) -> list[float]:
    """Deterministic 16-dim normalized vector for pgvector / cosine similarity."""
    raw = "|".join(p.strip().lower() for p in parts if p)
    digest = hashlib.sha256(raw.encode("utf-8")).digest()
    vec = [((digest[i] / 255.0) * 2.0 - 1.0) for i in range(15)]
    # 16th dim encodes normalized price band (0..1)
    vec.append(min(1.0, max(0.0, numeric_price / 20000.0)))
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [round(v / norm, 6) for v in vec]


def _get_conn() -> psycopg.Connection[Any]:
    conn = psycopg.connect(_raw_catalog_dsn(), row_factory=dict_row)
    if _HAS_PGVECTOR and register_vector is not None:
        register_vector(conn)
    return conn


def ensure_catalog_db_ready() -> None:
    """Create catalog tables if missing and seed 20-city hotels & food/cafes."""
    global _INITIALIZED, _HAS_PGVECTOR
    if _INITIALIZED:
        return

    with _INIT_LOCK:
        if _INITIALIZED:
            return
        with psycopg.connect(_raw_catalog_dsn(), autocommit=True, row_factory=dict_row) as conn:
            cur = conn.cursor()
            cur.execute("SELECT 1 FROM pg_available_extensions WHERE name = 'vector'")
            has_ext = cur.fetchone() is not None
            if has_ext:
                cur.execute("CREATE EXTENSION IF NOT EXISTS vector")
                _HAS_PGVECTOR = True
                if register_vector is not None:
                    register_vector(conn)
                vec_col = "vector(16)"
            else:
                _HAS_PGVECTOR = False
                vec_col = "DOUBLE PRECISION[]"

            cur.execute(
                f"""
                CREATE TABLE IF NOT EXISTS catalog_travel_modes (
                    id TEXT PRIMARY KEY,
                    mode_type TEXT NOT NULL,
                    origin_city TEXT NOT NULL,
                    destination_city TEXT NOT NULL,
                    provider_name TEXT NOT NULL,
                    service_code TEXT NOT NULL,
                    tier TEXT NOT NULL,
                    cabin_class TEXT NOT NULL,
                    departure_time TEXT NOT NULL,
                    arrival_time TEXT NOT NULL,
                    duration_label TEXT NOT NULL,
                    price_inr INTEGER NOT NULL,
                    amenities JSONB NOT NULL DEFAULT '[]'::jsonb,
                    image_url TEXT NOT NULL,
                    embedding {vec_col}
                );
                CREATE INDEX IF NOT EXISTS idx_catalog_travel_pair
                    ON catalog_travel_modes (LOWER(origin_city), LOWER(destination_city), mode_type);

                CREATE TABLE IF NOT EXISTS catalog_hotels (
                    id TEXT PRIMARY KEY,
                    city_id TEXT NOT NULL,
                    city_name TEXT NOT NULL,
                    hotel_name TEXT NOT NULL,
                    tier TEXT NOT NULL,
                    star_rating NUMERIC(2,1) NOT NULL,
                    nightly_inr INTEGER NOT NULL,
                    neighbourhood TEXT NOT NULL,
                    amenities JSONB NOT NULL DEFAULT '[]'::jsonb,
                    description TEXT NOT NULL,
                    image_url TEXT NOT NULL,
                    embedding {vec_col}
                );
                CREATE INDEX IF NOT EXISTS idx_catalog_hotels_city
                    ON catalog_hotels (LOWER(city_name), nightly_inr);

                CREATE TABLE IF NOT EXISTS catalog_food_cafes (
                    id TEXT PRIMARY KEY,
                    city_id TEXT NOT NULL,
                    city_name TEXT NOT NULL,
                    name TEXT NOT NULL,
                    category TEXT NOT NULL,
                    signature_dish TEXT NOT NULL,
                    avg_cost_for_two_inr INTEGER NOT NULL,
                    rating NUMERIC(2,1) NOT NULL,
                    review_count INTEGER NOT NULL DEFAULT 640,
                    price_tier TEXT NOT NULL DEFAULT 'casual',
                    neighbourhood TEXT NOT NULL,
                    image_url TEXT NOT NULL,
                    source_url TEXT NOT NULL,
                    embedding {vec_col}
                );
                ALTER TABLE catalog_food_cafes ADD COLUMN IF NOT EXISTS review_count INTEGER NOT NULL DEFAULT 640;
                ALTER TABLE catalog_food_cafes ADD COLUMN IF NOT EXISTS price_tier TEXT NOT NULL DEFAULT 'casual';
                CREATE INDEX IF NOT EXISTS idx_catalog_food_city
                    ON catalog_food_cafes (LOWER(city_name));

                CREATE TABLE IF NOT EXISTS booking_passenger_forms (
                    id TEXT PRIMARY KEY,
                    trip_id TEXT NOT NULL UNIQUE,
                    travel_mode_id TEXT NOT NULL,
                    travel_mode_type TEXT NOT NULL,
                    provider_name TEXT NOT NULL,
                    service_code TEXT NOT NULL,
                    travel_price_inr INTEGER NOT NULL,
                    hotel_id TEXT NOT NULL,
                    hotel_name TEXT NOT NULL,
                    hotel_nightly_inr INTEGER NOT NULL,
                    nights INTEGER NOT NULL DEFAULT 2,
                    total_amount_inr INTEGER NOT NULL,
                    traveller_details JSONB NOT NULL,
                    status TEXT NOT NULL DEFAULT 'form_saved',
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );

                CREATE TABLE IF NOT EXISTS booking_tickets (
                    id TEXT PRIMARY KEY,
                    trip_id TEXT NOT NULL UNIQUE,
                    form_id TEXT NOT NULL REFERENCES booking_passenger_forms(id),
                    razorpay_order_id TEXT NOT NULL,
                    razorpay_payment_id TEXT NOT NULL,
                    razorpay_signature TEXT NOT NULL,
                    payment_status TEXT NOT NULL,
                    amount_paise INTEGER NOT NULL,
                    currency TEXT NOT NULL DEFAULT 'INR',
                    travel_pnr TEXT NOT NULL,
                    travel_ticket JSONB NOT NULL,
                    hotel_confirmation_code TEXT NOT NULL,
                    hotel_voucher JSONB NOT NULL,
                    provider_execution_mode TEXT NOT NULL DEFAULT 'sandbox_simulated',
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );
                """
            )

            _seed_hotels_and_food(cur)
        _INITIALIZED = True


def _seed_hotels_and_food(cur: psycopg.Cursor[Any]) -> None:
    cur.execute("SELECT DISTINCT city_id FROM catalog_hotels")
    existing_hotel_cities = {str(r["city_id"]).lower() for r in cur.fetchall()}
    expected_city_ids = {c["id"].lower() for c in CANONICAL_DESTINATIONS}
    if not expected_city_ids.issubset(existing_hotel_cities):
        for city_idx, city in enumerate(CANONICAL_DESTINATIONS):
            cid = city["id"]
            if cid.lower() in existing_hotel_cities:
                continue
            cname = city["name"]
            for t_idx, (tier, suffix, rating, base_price, img_offset, desc) in enumerate(HOTEL_TIER_SPECS):
                # Deterministic per-city price variation
                nightly = base_price + ((city_idx * 173 + t_idx * 97) % 350)
                hid = f"hotel-{cid}-{t_idx + 1}-{tier}"
                hname = f"{cname} {suffix}"
                img = HOTEL_IMAGES[(city_idx + img_offset) % len(HOTEL_IMAGES)]
                amenities = (
                    ["Free Wi-Fi", "AC", "24h Desk"]
                    if tier == "budget"
                    else ["Breakfast Included", "Free Wi-Fi", "Fitness Centre"]
                    if tier == "standard"
                    else ["Pool & Spa", "Airport Transfer", "Rooftop Dining", "Breakfast"]
                    if tier == "premium"
                    else ["Private Butler", "Infinity Pool", "Heritage Spa", "Chauffeur Pick-up"]
                )
                emb = compute_catalog_embedding("hotel", cid, tier, hname, numeric_price=float(nightly))
                cur.execute(
                    """
                    INSERT INTO catalog_hotels (
                        id, city_id, city_name, hotel_name, tier, star_rating,
                        nightly_inr, neighbourhood, amenities, description, image_url, embedding
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s, %s)
                    ON CONFLICT (id) DO UPDATE SET
                        hotel_name = EXCLUDED.hotel_name,
                        tier = EXCLUDED.tier,
                        star_rating = EXCLUDED.star_rating,
                        nightly_inr = EXCLUDED.nightly_inr,
                        amenities = EXCLUDED.amenities,
                        description = EXCLUDED.description,
                        image_url = EXCLUDED.image_url,
                        embedding = EXCLUDED.embedding
                    """,
                    (
                        hid,
                        cid,
                        cname,
                        hname,
                        tier,
                        rating,
                        nightly,
                        f"Central {cname}",
                        json.dumps(amenities),
                        desc,
                        img,
                        emb,
                    ),
                )

    cur.execute("SELECT DISTINCT city_id FROM catalog_food_cafes")
    existing_food_cities = {str(r["city_id"]).lower() for r in cur.fetchall()}
    expected_food_ids = {k.lower() for k in CITY_FOOD_CURATED}
    if not expected_food_ids.issubset(existing_food_cities):
        for city_idx, city in enumerate(CANONICAL_DESTINATIONS):
            cid = city["id"]
            if cid.lower() in existing_food_cities:
                continue
            cname = city["name"]
            spots = CITY_FOOD_CURATED.get(cid) or CITY_FOOD_CURATED.get(cname.lower()) or []
            for f_idx, (name, cat, dish, cost, rating, reviews, hood, price_tier) in enumerate(spots):
                fid = f"food-{cid}-{f_idx + 1}"
                img = FOOD_IMAGES[(city_idx + f_idx) % len(FOOD_IMAGES)]
                src = f"https://www.google.com/maps/search/{name.replace(' ', '+')}+{cname.replace(' ', '+')}"
                emb = compute_catalog_embedding("food", cid, cat, name, dish, price_tier, numeric_price=float(cost))
                cur.execute(
                    """
                    INSERT INTO catalog_food_cafes (
                        id, city_id, city_name, name, category, signature_dish,
                        avg_cost_for_two_inr, rating, review_count, price_tier, neighbourhood,
                        image_url, source_url, embedding
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO UPDATE SET
                        name = EXCLUDED.name,
                        category = EXCLUDED.category,
                        signature_dish = EXCLUDED.signature_dish,
                        avg_cost_for_two_inr = EXCLUDED.avg_cost_for_two_inr,
                        rating = EXCLUDED.rating,
                        review_count = EXCLUDED.review_count,
                        price_tier = EXCLUDED.price_tier,
                        neighbourhood = EXCLUDED.neighbourhood,
                        image_url = EXCLUDED.image_url,
                        source_url = EXCLUDED.source_url,
                        embedding = EXCLUDED.embedding
                    """,
                    (fid, cid, cname, name, cat, dish, cost, rating, reviews, price_tier, hood, img, src, emb),
                )


def _city_code(city_name: str) -> str:
    lower = city_name.strip().lower()
    for c in CANONICAL_DESTINATIONS:
        if c["name"].lower() == lower or c["id"].lower() == lower:
            return c["code"]
    return lower[:3].upper() or "IND"


def _ensure_travel_modes_for_pair(origin: str, destination: str) -> None:
    ensure_catalog_db_ready()
    o_clean = origin.strip()
    d_clean = destination.strip()
    o_code = _city_code(o_clean)
    d_code = _city_code(d_clean)
    seed_hash = sum(ord(ch) for ch in (o_clean.lower() + d_clean.lower()))

    with _get_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT COUNT(*) AS cnt FROM catalog_travel_modes
            WHERE LOWER(origin_city) = LOWER(%s) AND LOWER(destination_city) = LOWER(%s)
            """,
            (o_clean, d_clean),
        )
        if int((cur.fetchone() or {}).get("cnt", 0)) >= 12:
            return

        # 4 price ranges for FLIGHT, 4 for RAIL, 4 for BUS = 12 rich options per route pair
        specs = [
            # Flights
            ("FLIGHT", "budget", "Air India Express", f"IX-{210 + seed_hash % 70}", "Saver Economy", "06:15", "08:05", "1h 50m", 3290 + (seed_hash % 400), ["Cabin Bag 7kg", "Web Check-in"], FLIGHT_IMAGES[0]),
            ("FLIGHT", "standard", "IndiGo", f"6E-{405 + seed_hash % 90}", "Economy Flex", "10:30", "12:15", "1h 45m", 4650 + (seed_hash % 600), ["15kg Check-in", "Free Seat Select", "Snack"], FLIGHT_IMAGES[1]),
            ("FLIGHT", "premium", "Akasa Air", f"QP-{1120 + seed_hash % 80}", "Stretch / XL Seat", "15:40", "17:25", "1h 45m", 6450 + (seed_hash % 700), ["Extra Legroom", "Priority Boarding", "Hot Meal"], FLIGHT_IMAGES[2]),
            ("FLIGHT", "luxury", "Air India (Vistara)", f"AI-{802 + seed_hash % 60}", "Business Class", "19:10", "20:55", "1h 45m", 12900 + (seed_hash % 1500), ["Lounge Access", "35kg Baggage", "Gourmet Dining"], FLIGHT_IMAGES[3]),
            # Railways
            ("RAIL", "budget", "Indian Railways Express", f"121{10 + seed_hash % 80}", "Sleeper (SL) / 2S", "21:15", "09:45 (+1)", "12h 30m", 485 + (seed_hash % 120), ["Reserved Berth", "IRCTC E-Catering"], RAIL_IMAGES[0]),
            ("RAIL", "standard", "Superfast AC Express", f"129{20 + seed_hash % 70}", "3A AC Three Tier", "22:10", "08:50 (+1)", "10h 40m", 1280 + (seed_hash % 240), ["AC Coach", "Bedding Included", "Charging Point"], RAIL_IMAGES[1]),
            ("RAIL", "premium", "Rajdhani / Duronto", f"122{30 + seed_hash % 60}", "2A AC Two Tier", "18:30", "06:10 (+1)", "11h 40m", 2150 + (seed_hash % 320), ["Curtained Berth", "Meals Included", "Wi-Fi Lounge"], RAIL_IMAGES[2]),
            ("RAIL", "luxury", "Vande Bharat Express", f"209{10 + seed_hash % 40}", "Executive Chair Car (EC)", "06:00", "13:15", "7h 15m", 2950 + (seed_hash % 450), ["180° Revolving Seats", "Gourmet Meal", "Automatic Doors"], RAIL_IMAGES[3]),
            # Buses
            ("BUS", "budget", "RedBus Classic Express", f"RB-{101 + seed_hash % 89}", "AC Seater Pushback", "22:00", "07:30 (+1)", "9h 30m", 790 + (seed_hash % 180), ["Charging Port", "Live GPS Track"], BUS_IMAGES[0]),
            ("BUS", "standard", "IntrCity SmartBus", f"IC-{310 + seed_hash % 75}", "AC Sleeper 2+1", "21:30", "06:45 (+1)", "9h 15m", 1320 + (seed_hash % 220), ["Private Cabin", "Washroom Onboard", "Blanket & Water"], BUS_IMAGES[1]),
            ("BUS", "premium", "NueGo Electric Coach", f"NG-{505 + seed_hash % 65}", "EV Luxury Recliner", "14:00", "22:10", "8h 10m", 1680 + (seed_hash % 260), ["Zero-Emission EV", "Lounge Boarding", "Noise-Free Cabin"], BUS_IMAGES[2]),
            ("BUS", "luxury", "Zingbus Maxx Volvo 9600", f"ZM-{900 + seed_hash % 50}", "Volvo 9600 Multi-Axle Sleeper", "20:45", "05:40 (+1)", "8h 55m", 2290 + (seed_hash % 350), ["Gold Class Meals", "Air Suspension", "Concierge"], BUS_IMAGES[3]),
        ]

        for mode_type, tier, provider, code, cabin, dep, arr, dur, price, amenities, img in specs:
            row_id = f"{mode_type.lower()}-{o_code.lower()}-{d_code.lower()}-{tier}"
            emb = compute_catalog_embedding(mode_type, o_clean, d_clean, tier, provider, numeric_price=float(price))
            cur.execute(
                """
                INSERT INTO catalog_travel_modes (
                    id, mode_type, origin_city, destination_city, provider_name, service_code,
                    tier, cabin_class, departure_time, arrival_time, duration_label,
                    price_inr, amenities, image_url, embedding
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s)
                ON CONFLICT (id) DO NOTHING
                """,
                (
                    row_id,
                    mode_type,
                    o_clean,
                    d_clean,
                    provider,
                    code,
                    tier,
                    cabin,
                    dep,
                    arr,
                    dur,
                    price,
                    json.dumps(amenities),
                    img,
                    emb,
                ),
            )
        conn.commit()


def query_travel_modes(
    *,
    origin: str,
    destination: str,
    mode_type: str | None = None,
    max_budget: int | None = None,
) -> list[dict[str, Any]]:
    _ensure_travel_modes_for_pair(origin, destination)
    with _get_conn() as conn:
        cur = conn.cursor()
        clauses = ["LOWER(origin_city) = LOWER(%s)", "LOWER(destination_city) = LOWER(%s)"]
        params: list[Any] = [origin.strip(), destination.strip()]
        if mode_type and mode_type.upper() in {"FLIGHT", "RAIL", "BUS"}:
            clauses.append("mode_type = %s")
            params.append(mode_type.upper())
        if max_budget and max_budget > 0:
            clauses.append("price_inr <= %s")
            params.append(max_budget)

        sql_str = f"""
            SELECT id, mode_type, origin_city, destination_city, provider_name, service_code,
                   tier, cabin_class, departure_time, arrival_time, duration_label,
                   price_inr, amenities, image_url
            FROM catalog_travel_modes
            WHERE {' AND '.join(clauses)}
            ORDER BY mode_type ASC, price_inr ASC
        """
        cur.execute(sql_str, params)
        rows = cur.fetchall()
        # If budget filter hid everything, return all options so user can still pick
        if not rows and max_budget:
            return query_travel_modes(origin=origin, destination=destination, mode_type=mode_type, max_budget=None)
        return [{**dict(r), "data_source": "curated_reference", "is_live_quote": False} for r in rows]


def query_hotels(*, city: str, max_budget: int | None = None) -> list[dict[str, Any]]:
    ensure_catalog_db_ready()
    with _get_conn() as conn:
        cur = conn.cursor()
        clauses = ["(LOWER(city_name) = LOWER(%s) OR LOWER(city_id) = LOWER(%s))"]
        params: list[Any] = [city.strip(), city.strip()]
        if max_budget and max_budget > 0:
            clauses.append("nightly_inr <= %s")
            params.append(max_budget)

        cur.execute(
            f"""
            SELECT * FROM (
                SELECT DISTINCT ON (LOWER(city_id), LOWER(hotel_name))
                       id, city_id, city_name, hotel_name, tier, star_rating::float AS star_rating,
                       nightly_inr, neighbourhood, amenities, description, image_url
                FROM catalog_hotels
                WHERE {' AND '.join(clauses)}
                ORDER BY LOWER(city_id), LOWER(hotel_name),
                         CASE WHEN id ~ '^hotel-[a-z0-9-]+-[0-9]+-' THEN 0 ELSE 1 END,
                         nightly_inr ASC
            ) deduped
            ORDER BY nightly_inr ASC
            """,
            params,
        )
        rows = cur.fetchall()
        if not rows and max_budget:
            return query_hotels(city=city, max_budget=None)
        return [{**dict(r), "data_source": "curated_reference", "is_live_quote": False} for r in rows]


def query_food_cafes(*, city: str) -> list[dict[str, Any]]:
    ensure_catalog_db_ready()
    with _get_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT id, city_id, city_name, name, category, signature_dish,
                   avg_cost_for_two_inr, rating::float AS rating, review_count,
                   price_tier, neighbourhood, image_url, source_url
            FROM catalog_food_cafes
            WHERE LOWER(city_name) = LOWER(%s) OR LOWER(city_id) = LOWER(%s)
            ORDER BY avg_cost_for_two_inr ASC, rating DESC
            """,
            (city.strip(), city.strip()),
        )
        return [{**dict(r), "data_source": "curated_reference", "is_live_quote": False} for r in cur.fetchall()]


def save_booking_form_record(
    *,
    trip_id: str,
    travel_mode_id: str,
    travel_mode_type: str,
    provider_name: str,
    service_code: str,
    travel_price_inr: int,
    hotel_id: str,
    hotel_name: str,
    hotel_nightly_inr: int,
    nights: int,
    traveller_details: dict[str, Any],
) -> dict[str, Any]:
    ensure_catalog_db_ready()
    total_inr = max(1, travel_price_inr + (hotel_nightly_inr * max(1, nights)))
    form_id = str(uuid4())
    with _get_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO booking_passenger_forms (
                id, trip_id, travel_mode_id, travel_mode_type, provider_name, service_code,
                travel_price_inr, hotel_id, hotel_name, hotel_nightly_inr, nights,
                total_amount_inr, traveller_details, status
            ) VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, 'form_saved'
            )
            ON CONFLICT (trip_id) DO UPDATE SET
                travel_mode_id = EXCLUDED.travel_mode_id,
                travel_mode_type = EXCLUDED.travel_mode_type,
                provider_name = EXCLUDED.provider_name,
                service_code = EXCLUDED.service_code,
                travel_price_inr = EXCLUDED.travel_price_inr,
                hotel_id = EXCLUDED.hotel_id,
                hotel_name = EXCLUDED.hotel_name,
                hotel_nightly_inr = EXCLUDED.hotel_nightly_inr,
                nights = EXCLUDED.nights,
                total_amount_inr = EXCLUDED.total_amount_inr,
                traveller_details = EXCLUDED.traveller_details,
                status = 'form_saved',
                updated_at = NOW()
            RETURNING id, trip_id, travel_mode_id, travel_mode_type, provider_name, service_code,
                      travel_price_inr, hotel_id, hotel_name, hotel_nightly_inr, nights,
                      total_amount_inr, traveller_details, status, created_at, updated_at
            """,
            (
                form_id,
                trip_id,
                travel_mode_id,
                travel_mode_type,
                provider_name,
                service_code,
                travel_price_inr,
                hotel_id,
                hotel_name,
                hotel_nightly_inr,
                max(1, nights),
                total_inr,
                json.dumps(traveller_details),
            ),
        )
        row = dict(cur.fetchone() or {})
        conn.commit()
        return row


def get_booking_state_for_trip(trip_id: str) -> dict[str, Any]:
    ensure_catalog_db_ready()
    with _get_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT id, trip_id, travel_mode_id, travel_mode_type, provider_name, service_code,
                   travel_price_inr, hotel_id, hotel_name, hotel_nightly_inr, nights,
                   total_amount_inr, traveller_details, status, created_at, updated_at
            FROM booking_passenger_forms
            WHERE trip_id = %s
            """,
            (trip_id,),
        )
        form_row = cur.fetchone()
        cur.execute(
            """
            SELECT id, trip_id, form_id, razorpay_order_id, razorpay_payment_id,
                   payment_status, amount_paise, currency, travel_pnr, travel_ticket,
                   hotel_confirmation_code, hotel_voucher, provider_execution_mode, created_at
            FROM booking_tickets
            WHERE trip_id = %s
            """,
            (trip_id,),
        )
        ticket_row = cur.fetchone()
        return {
            "form": dict(form_row) if form_row else None,
            "ticket": dict(ticket_row) if ticket_row else None,
        }


def save_issued_tickets(
    *,
    trip_id: str,
    form_id: str,
    razorpay_order_id: str,
    razorpay_payment_id: str,
    razorpay_signature: str,
    amount_paise: int,
    currency: str,
    travel_pnr: str,
    travel_ticket: dict[str, Any],
    hotel_confirmation_code: str,
    hotel_voucher: dict[str, Any],
    provider_execution_mode: str = "sandbox_simulated",
) -> dict[str, Any]:
    ensure_catalog_db_ready()
    ticket_id = str(uuid4())
    with _get_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO booking_tickets (
                id, trip_id, form_id, razorpay_order_id, razorpay_payment_id,
                razorpay_signature, payment_status, amount_paise, currency,
                travel_pnr, travel_ticket, hotel_confirmation_code, hotel_voucher,
                provider_execution_mode
            ) VALUES (
                %s, %s, %s, %s, %s, %s, 'captured', %s, %s, %s, %s::jsonb, %s, %s::jsonb, %s
            )
            ON CONFLICT (trip_id) DO UPDATE SET
                razorpay_order_id = EXCLUDED.razorpay_order_id,
                razorpay_payment_id = EXCLUDED.razorpay_payment_id,
                razorpay_signature = EXCLUDED.razorpay_signature,
                payment_status = 'captured',
                amount_paise = EXCLUDED.amount_paise,
                travel_pnr = EXCLUDED.travel_pnr,
                travel_ticket = EXCLUDED.travel_ticket,
                hotel_confirmation_code = EXCLUDED.hotel_confirmation_code,
                hotel_voucher = EXCLUDED.hotel_voucher,
                provider_execution_mode = EXCLUDED.provider_execution_mode
            RETURNING id, trip_id, form_id, razorpay_order_id, razorpay_payment_id,
                      payment_status, amount_paise, currency, travel_pnr, travel_ticket,
                      hotel_confirmation_code, hotel_voucher, provider_execution_mode, created_at
            """,
            (
                ticket_id,
                trip_id,
                form_id,
                razorpay_order_id,
                razorpay_payment_id,
                razorpay_signature,
                amount_paise,
                currency,
                travel_pnr,
                json.dumps(travel_ticket),
                hotel_confirmation_code,
                json.dumps(hotel_voucher),
                provider_execution_mode,
            ),
        )
        ticket_row = dict(cur.fetchone() or {})
        cur.execute(
            "UPDATE booking_passenger_forms SET status = 'ticket_issued', updated_at = NOW() WHERE id = %s",
            (form_id,),
        )
        conn.commit()
        return ticket_row
