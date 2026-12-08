"""Provider-ready AI Booking Execution Agent + Razorpay Test-Mode Checkout."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime, timezone
import hashlib
import hmac
from typing import Any
from uuid import uuid4

import httpx

from app.core.config import settings
from app.db.catalog_db import (
    get_booking_state_for_trip,
    save_booking_form_record,
    save_issued_tickets,
)


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _mask_id(id_number: str) -> str:
    clean = (id_number or "").strip()
    if len(clean) <= 4:
        return "XXXX"
    return f"{'X' * (len(clean) - 4)}{clean[-4:]}"


class TravelProviderAdapter(ABC):
    """Abstract adapter for real travel providers (IRCTC, RedBus, Amadeus/NDC Flights)."""

    @abstractmethod
    def book_travel(self, form_row: dict[str, Any], trip_meta: dict[str, Any]) -> tuple[str, dict[str, Any]]:
        """Execute travel booking using saved passenger form details and return (pnr, ticket_payload)."""


class HotelProviderAdapter(ABC):
    """Abstract adapter for real hotel partners (OYO, MakeMyTrip, Booking.com, Taj/Marriott)."""

    @abstractmethod
    def book_hotel(self, form_row: dict[str, Any], trip_meta: dict[str, Any]) -> tuple[str, dict[str, Any]]:
        """Execute hotel booking using saved guest form details and return (confirmation_code, voucher_payload)."""


class SandboxTravelProviderAdapter(TravelProviderAdapter):
    """Realistic sandbox ticket issuer; swap with live IRCTC/RedBus/Flight adapter when integrated."""

    def book_travel(self, form_row: dict[str, Any], trip_meta: dict[str, Any]) -> tuple[str, dict[str, Any]]:
        mode = str(form_row.get("travel_mode_type") or "FLIGHT").upper()
        details = form_row.get("traveller_details") or {}
        seed = hashlib.sha256(f"{form_row.get('id')}:{mode}".encode("utf-8")).hexdigest().upper()
        origin = trip_meta.get("origin") or details.get("origin") or "Origin"
        destination = trip_meta.get("destination") or details.get("destination") or "Destination"
        dep_date = trip_meta.get("departure_date") or "2026-12-15"

        if mode == "RAIL":
            pnr = f"{int(seed[:10], 16) % 9000000000 + 1000000000}"
            coach = f"B{(int(seed[2:4], 16) % 6) + 1}"
            berth_num = (int(seed[4:6], 16) % 64) + 1
            berth_pref = details.get("seat_preference") or "Lower Berth"
            ticket = {
                "ticket_type": "IRCTC Electronic Reservation Slip (ERS)",
                "pnr": pnr,
                "train_number": form_row.get("service_code"),
                "train_name": form_row.get("provider_name"),
                "from_station": f"{origin} Jn",
                "to_station": f"{destination} Central",
                "journey_date": dep_date,
                "departure_time": details.get("departure_time") or "22:10",
                "arrival_time": details.get("arrival_time") or "08:50 (+1)",
                "class": details.get("cabin_class") or "3A (AC Three Tier)",
                "quota": "GN (General)",
                "coach": coach,
                "berth": f"{berth_num} ({berth_pref})",
                "passenger_name": details.get("full_name") or "Traveller",
                "age_gender": f"{details.get('age', 28)} / {details.get('gender', 'M')}",
                "id_proof": f"{details.get('id_type', 'Aadhaar')} ({_mask_id(str(details.get('id_number', '')))})",
                "meal_preference": details.get("meal_preference") or "Veg Standard",
                "fare_inr": form_row.get("travel_price_inr"),
                "booking_status": "CNF (Confirmed)",
                "issued_at": _utcnow_iso(),
            }
            return pnr, ticket

        if mode == "BUS":
            pnr = f"RB{seed[:8]}"
            seat_no = f"L{(int(seed[2:4], 16) % 18) + 1}"
            ticket = {
                "ticket_type": "RedBus / SmartBus M-Ticket",
                "ticket_number": pnr,
                "operator": form_row.get("provider_name"),
                "bus_service_code": form_row.get("service_code"),
                "bus_type": details.get("cabin_class") or "AC Sleeper 2+1",
                "from_city": origin,
                "to_city": destination,
                "boarding_point": f"{origin} Central Bus Stand (Platform 4)",
                "dropping_point": f"{destination} City Centre Hub",
                "journey_date": dep_date,
                "departure_time": details.get("departure_time") or "21:30",
                "arrival_time": details.get("arrival_time") or "06:45 (+1)",
                "seat_number": seat_no,
                "passenger_name": details.get("full_name") or "Traveller",
                "phone": details.get("phone") or "+91-98XXXXXX10",
                "id_proof": f"{details.get('id_type', 'Aadhaar')} ({_mask_id(str(details.get('id_number', '')))})",
                "fare_inr": form_row.get("travel_price_inr"),
                "booking_status": "CONFIRMED",
                "issued_at": _utcnow_iso(),
            }
            return pnr, ticket

        # FLIGHT
        pnr = f"{seed[:6]}"
        seat_row = (int(seed[2:4], 16) % 24) + 2
        seat_col = ["A", "C", "D", "F"][int(seed[4:6], 16) % 4]
        gate = f"G{(int(seed[6:8], 16) % 18) + 1}"
        ticket = {
            "ticket_type": "Domestic Airline E-Ticket & Boarding Pass",
            "pnr": pnr,
            "airline": form_row.get("provider_name"),
            "flight_number": form_row.get("service_code"),
            "cabin_class": details.get("cabin_class") or "Economy",
            "origin_airport": f"{origin} Airport (Terminal 1)",
            "destination_airport": f"{destination} Airport (Terminal 2)",
            "departure_date": dep_date,
            "departure_time": details.get("departure_time") or "10:30",
            "arrival_time": details.get("arrival_time") or "12:15",
            "gate": gate,
            "seat": f"{seat_row}{seat_col} ({details.get('seat_preference') or 'Window'})",
            "baggage": "15 kg Check-in + 7 kg Cabin",
            "passenger_name": details.get("full_name") or "Traveller",
            "id_proof": f"{details.get('id_type', 'Aadhaar')} ({_mask_id(str(details.get('id_number', '')))})",
            "meal_preference": details.get("meal_preference") or "Standard",
            "fare_inr": form_row.get("travel_price_inr"),
            "booking_status": "CONFIRMED (HK)",
            "issued_at": _utcnow_iso(),
        }
        return pnr, ticket


class SandboxHotelProviderAdapter(HotelProviderAdapter):
    """Realistic sandbox hotel voucher issuer; swap with live hotel partner API when integrated."""

    def book_hotel(self, form_row: dict[str, Any], trip_meta: dict[str, Any]) -> tuple[str, dict[str, Any]]:
        details = form_row.get("traveller_details") or {}
        seed = hashlib.sha256(f"{form_row.get('id')}:HOTEL".encode("utf-8")).hexdigest().upper()
        conf_code = f"HTL-{seed[:8]}"
        nights = int(form_row.get("nights") or 2)
        nightly = int(form_row.get("hotel_nightly_inr") or 3850)
        voucher = {
            "voucher_type": "Confirmed Hotel Accommodation Voucher",
            "confirmation_code": conf_code,
            "hotel_name": form_row.get("hotel_name"),
            "city": trip_meta.get("destination") or details.get("destination") or "Destination",
            "check_in_date": trip_meta.get("departure_date") or "2026-12-15",
            "check_out_date": trip_meta.get("return_date") or "2026-12-17",
            "check_in_time": details.get("check_in_time") or "14:00",
            "nights": nights,
            "room_type": details.get("room_preference") or "Deluxe King Room (Breakfast Included)",
            "guest_name": details.get("full_name") or "Guest",
            "guest_email": details.get("email") or "",
            "guest_phone": details.get("phone") or "",
            "special_requests": details.get("special_requests") or "Early check-in if available",
            "nightly_rate_inr": nightly,
            "total_stay_inr": nightly * nights,
            "booking_status": "CONFIRMED",
            "issued_at": _utcnow_iso(),
        }
        return conf_code, voucher


class BookingExecutionAgent:
    """Orchestrates form persistence, Razorpay order/payment, and provider ticket issuance."""

    def __init__(
        self,
        travel_adapter: TravelProviderAdapter | None = None,
        hotel_adapter: HotelProviderAdapter | None = None,
    ) -> None:
        self.travel_adapter = travel_adapter or SandboxTravelProviderAdapter()
        self.hotel_adapter = hotel_adapter or SandboxHotelProviderAdapter()

    def save_form(
        self,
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
        return save_booking_form_record(
            trip_id=trip_id,
            travel_mode_id=travel_mode_id,
            travel_mode_type=travel_mode_type,
            provider_name=provider_name,
            service_code=service_code,
            travel_price_inr=travel_price_inr,
            hotel_id=hotel_id,
            hotel_name=hotel_name,
            hotel_nightly_inr=hotel_nightly_inr,
            nights=nights,
            traveller_details=traveller_details,
        )

    def create_razorpay_order(self, *, trip_id: str) -> dict[str, Any]:
        state = get_booking_state_for_trip(trip_id)
        form_row = state.get("form")
        if not form_row:
            raise ValueError("Booking form must be saved before creating a Razorpay order.")

        total_inr = int(form_row["total_amount_inr"])
        amount_paise = max(100, total_inr * 100)
        key_id = (settings.razorpay_key_id or "rzp_test_travelgenie").strip()
        key_secret = (
            settings.razorpay_key_secret.get_secret_value().strip()
            if settings.razorpay_key_secret
            else "sandbox_secret"
        )

        order_id = f"order_{uuid4().hex[:14]}"
        razorpay_source = "sandbox_simulated"

        # Attempt real Razorpay Test-Mode Order API call when test keys are configured
        if key_id.startswith("rzp_test_") and key_secret and key_secret != "sandbox_secret":
            try:
                with httpx.Client(timeout=settings.razorpay_timeout_seconds) as client:
                    resp = client.post(
                        f"{settings.razorpay_base_url.rstrip('/')}/orders",
                        auth=(key_id, key_secret),
                        json={
                            "amount": amount_paise,
                            "currency": "INR",
                            "receipt": f"tg_{trip_id[:16]}",
                            "notes": {
                                "trip_id": trip_id,
                                "travel_mode": form_row["provider_name"],
                                "hotel": form_row["hotel_name"],
                            },
                        },
                    )
                    if resp.status_code in (200, 201):
                        data = resp.json()
                        if data.get("id"):
                            order_id = str(data["id"])
                            razorpay_source = "razorpay_test_api"
            except Exception:
                # Graceful offline/sandbox fallback so local/demo checkout never breaks
                pass

        return {
            "order_id": order_id,
            "key_id": key_id,
            "amount_paise": amount_paise,
            "amount_inr": total_inr,
            "currency": "INR",
            "mode": "test",
            "razorpay_source": razorpay_source,
            "form": form_row,
        }

    def complete_payment_and_issue_tickets(
        self,
        *,
        trip_id: str,
        order_id: str,
        trip_meta: dict[str, Any],
        payment_method: str = "Razorpay Test Checkout",
    ) -> dict[str, Any]:
        state = get_booking_state_for_trip(trip_id)
        form_row = state.get("form")
        if not form_row:
            raise ValueError("No saved booking form found for this trip.")

        amount_paise = max(100, int(form_row["total_amount_inr"]) * 100)
        payment_id = f"pay_{uuid4().hex[:14]}"
        key_secret = (
            settings.razorpay_key_secret.get_secret_value().strip()
            if settings.razorpay_key_secret
            else "sandbox_secret"
        )
        signature = hmac.new(
            key_secret.encode("utf-8"),
            f"{order_id}|{payment_id}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

        travel_pnr, travel_ticket = self.travel_adapter.book_travel(form_row, trip_meta)
        travel_ticket["payment_method"] = payment_method
        hotel_code, hotel_voucher = self.hotel_adapter.book_hotel(form_row, trip_meta)
        hotel_voucher["payment_method"] = payment_method

        ticket_row = save_issued_tickets(
            trip_id=trip_id,
            form_id=str(form_row["id"]),
            razorpay_order_id=order_id,
            razorpay_payment_id=payment_id,
            razorpay_signature=signature,
            amount_paise=amount_paise,
            currency="INR",
            travel_pnr=travel_pnr,
            travel_ticket=travel_ticket,
            hotel_confirmation_code=hotel_code,
            hotel_voucher=hotel_voucher,
            provider_execution_mode="sandbox_simulated",
        )
        return {
            "status": "ticket_issued",
            "ticket": ticket_row,
            "form": get_booking_state_for_trip(trip_id)["form"],
        }
