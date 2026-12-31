import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  ArrowRight,
  Building2,
  CheckCircle2,
  CreditCard,
  Download,
  FileText,
  Hotel,
  Plane,
  ShieldCheck,
  Ticket,
  Train,
  Bus,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import {
  completeTripRazorpayPayment,
  createTripRazorpayOrder,
  getCatalogHotels,
  getCatalogTravelModes,
  getTripBookingStatus,
  saveTripBookingForm,
  type BookingTicketRecord,
  type TravellerFormDetails,
} from "../../../api/trips";
import { Button } from "../../../components/ui/Button";
import { Card } from "../../../components/ui/Card";
import { ErrorState } from "../../../components/ui/StatusStates";
import type { TripResponse } from "../../../types/api";

interface StoredTransportSelection {
  id: string;
  title: string;
  subtitle?: string;
  duration?: string;
  priceInr: number;
  imageUrl?: string;
  mode: string;
  providerName?: string;
  serviceCode?: string;
  cabinClass?: string;
  departureTime?: string;
  arrivalTime?: string;
}

interface StoredHotelSelection {
  id: string;
  name: string;
  tier?: string;
  nightlyInr: number;
  totalStayInr?: number;
  rating?: number;
  imageUrl?: string;
}

interface BookingExecutionSectionProps {
  trip: TripResponse;
  executionLaunched: boolean;
  onBackToReview: () => void;
}

function downloadJsonFile(filename: string, data: unknown) {
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

function formatTicketField(val: unknown, fallback = "—"): string {
  if (val === null || val === undefined) return fallback;
  if (typeof val === "string" || typeof val === "number" || typeof val === "boolean") {
    return String(val) || fallback;
  }
  return JSON.stringify(val);
}

export function BookingExecutionSection({
  trip,
  executionLaunched,
  onBackToReview,
}: Readonly<BookingExecutionSectionProps>) {
  const queryClient = useQueryClient();
  const nights = Math.max(
    1,
    Math.round(
      (new Date(trip.return_date).getTime() - new Date(trip.departure_date).getTime()) /
        (1000 * 60 * 60 * 24)
    )
  );

  // Load chosen transport & hotel from localStorage, with 20-city PostgreSQL catalog fallback
  const [storedTransport] = useState<StoredTransportSelection | null>(() => {
    if (typeof window === "undefined") return null;
    try {
      const raw = window.localStorage.getItem("tg_selected_transport");
      return raw ? (JSON.parse(raw) as StoredTransportSelection) : null;
    } catch {
      return null;
    }
  });

  const [storedHotel] = useState<StoredHotelSelection | null>(() => {
    if (typeof window === "undefined") return null;
    try {
      const raw = window.localStorage.getItem("tg_selected_hotel");
      return raw ? (JSON.parse(raw) as StoredHotelSelection) : null;
    } catch {
      return null;
    }
  });

  const catalogTravelQuery = useQuery({
    queryKey: ["approvals-catalog-travel", trip.origin, trip.destination],
    queryFn: () => getCatalogTravelModes(trip.origin || trip.destination, trip.destination),
    enabled: Boolean(trip.origin),
    staleTime: 5 * 60 * 1000,
  });

  const catalogHotelsQuery = useQuery({
    queryKey: ["approvals-catalog-hotels", trip.destination],
    queryFn: () => getCatalogHotels(trip.destination),
    staleTime: 5 * 60 * 1000,
  });

  const bookingStatusQuery = useQuery({
    queryKey: ["trip-booking-status", trip.trip_id],
    queryFn: () => getTripBookingStatus(trip.trip_id),
    enabled: Boolean(trip.trip_id),
  });

  const chosenTravel = useMemo<StoredTransportSelection>(() => {
    if (storedTransport?.id) {
      return storedTransport;
    }
    const first = catalogTravelQuery.data?.items?.[0];
    if (first) {
      return {
        id: first.id,
        title: `${first.provider_name} (${first.service_code})`,
        subtitle: `${first.tier.toUpperCase()} • ${first.cabin_class} • ${first.departure_time} → ${first.arrival_time}`,
        duration: first.duration_label,
        priceInr: first.price_inr * Math.max(1, trip.travellers),
        imageUrl: first.image_url,
        mode: first.mode_type,
        providerName: first.provider_name,
        serviceCode: first.service_code,
        cabinClass: first.cabin_class,
        departureTime: first.departure_time,
        arrivalTime: first.arrival_time,
      };
    }
    return {
      id: "default-travel",
      title: `IndiGo Express (${trip.origin} → ${trip.destination})`,
      subtitle: "Standard Economy • 10:30 → 12:15",
      duration: "1h 45m",
      priceInr: 4650 * Math.max(1, trip.travellers),
      mode: "FLIGHT",
      providerName: "IndiGo",
      serviceCode: "6E-405",
      cabinClass: "Economy Flex",
      departureTime: "10:30",
      arrivalTime: "12:15",
    };
  }, [storedTransport, catalogTravelQuery.data, trip.origin, trip.destination, trip.travellers]);

  const chosenHotel = useMemo<StoredHotelSelection>(() => {
    if (storedHotel?.id) {
      return storedHotel;
    }
    const first = catalogHotelsQuery.data?.items?.[1] ?? catalogHotelsQuery.data?.items?.[0];
    if (first) {
      return {
        id: first.id,
        name: first.hotel_name,
        tier: `${first.tier.toUpperCase()} • ${first.neighbourhood}`,
        nightlyInr: first.nightly_inr,
        totalStayInr: first.nightly_inr * nights,
        rating: first.star_rating,
        imageUrl: first.image_url,
      };
    }
    return {
      id: "default-hotel",
      name: `${trip.destination} Residency Boutique Hotel`,
      tier: "STANDARD • City Centre",
      nightlyInr: 3850,
      totalStayInr: 3850 * nights,
      rating: 4.4,
    };
  }, [storedHotel, catalogHotelsQuery.data, trip.destination, nights]);

  // Booking step: "form" -> "razorpay" -> "tickets"
  const [stage, setStage] = useState<"form" | "razorpay" | "tickets">("form");
  const [razorpayOrder, setRazorpayOrder] = useState<{
    order_id: string;
    key_id: string;
    amount_paise: number;
    amount_inr: number;
    currency: string;
    razorpay_source: string;
  } | null>(null);
  const [paymentMethod, setPaymentMethod] = useState("UPI (Razorpay Test)");
  const [issuedTicket, setIssuedTicket] = useState<BookingTicketRecord | null>(null);

  const [formState, setFormState] = useState<TravellerFormDetails>({
    full_name: "",
    age: 28,
    gender: "Male",
    id_type: "Aadhaar",
    id_number: "",
    phone: "",
    email: "",
    seat_preference: "Window / Lower Berth",
    meal_preference: "Veg Standard",
    room_preference: "Deluxe King Room (Breakfast Included)",
    check_in_time: "14:00",
    special_requests: "",
  });
  const [formError, setFormError] = useState<string | null>(null);

  // Restore saved form or issued tickets from PostgreSQL on mount
  useEffect(() => {
    const data = bookingStatusQuery.data;
    if (!data) return;
    if (data.form?.traveller_details) {
      setFormState((prev) => ({ ...prev, ...data.form!.traveller_details }));
    }
    if (data.ticket) {
      setIssuedTicket(data.ticket);
      setStage("tickets");
    }
  }, [bookingStatusQuery.data]);

  const saveAndCreateOrderMutation = useMutation({
    mutationFn: async () => {
      const providerName = chosenTravel.providerName || chosenTravel.title.split("•")[0]?.trim() || "Travel Operator";
      const serviceCode = chosenTravel.serviceCode || chosenTravel.id.toUpperCase();
      await saveTripBookingForm(trip.trip_id, {
        travel_mode_id: chosenTravel.id,
        travel_mode_type: chosenTravel.mode || "FLIGHT",
        provider_name: providerName,
        service_code: serviceCode,
        travel_price_inr: chosenTravel.priceInr,
        hotel_id: chosenHotel.id,
        hotel_name: chosenHotel.name,
        hotel_nightly_inr: chosenHotel.nightlyInr,
        nights,
        traveller_details: {
          ...formState,
          origin: trip.origin || trip.destination,
          destination: trip.destination,
          cabin_class: chosenTravel.cabinClass || chosenTravel.subtitle || "Standard",
          departure_time: chosenTravel.departureTime || "10:30",
          arrival_time: chosenTravel.arrivalTime || "12:15",
        },
      });
      return createTripRazorpayOrder(trip.trip_id);
    },
    onSuccess: (orderRes) => {
      setRazorpayOrder(orderRes);
      setStage("razorpay");
      void queryClient.invalidateQueries({ queryKey: ["trip-booking-status", trip.trip_id] });
    },
  });

  const makePaymentMutation = useMutation({
    mutationFn: () => {
      if (!razorpayOrder) throw new Error("Razorpay order not initialized.");
      return completeTripRazorpayPayment(trip.trip_id, {
        order_id: razorpayOrder.order_id,
        payment_method: paymentMethod,
        origin: trip.origin || trip.destination,
        destination: trip.destination,
        departure_date: trip.departure_date,
        return_date: trip.return_date,
      });
    },
    onSuccess: (res) => {
      setIssuedTicket(res.ticket);
      setStage("tickets");
      void queryClient.invalidateQueries({ queryKey: ["trip-booking-status", trip.trip_id] });
    },
  });

  const handleContinueToPayment = () => {
    setFormError(null);
    if (formState.full_name.trim().length < 2) {
      setFormError("Please enter the primary passenger/guest full name.");
      return;
    }
    if (formState.id_number.trim().length < 4) {
      setFormError("Please enter a valid Government ID number (Aadhaar / Passport / PAN).");
      return;
    }
    if (formState.phone.trim().length < 7) {
      setFormError("Please enter a valid mobile number for ticket SMS/WhatsApp alerts.");
      return;
    }
    if (!formState.email.includes("@")) {
      setFormError("Please enter a valid email address for e-ticket delivery.");
      return;
    }
    saveAndCreateOrderMutation.mutate();
  };

  const totalBookingInr = chosenTravel.priceInr + chosenHotel.nightlyInr * nights;
  let TravelModeIcon = Plane;
  if (chosenTravel.mode === "RAIL") {
    TravelModeIcon = Train;
  } else if (chosenTravel.mode === "BUS") {
    TravelModeIcon = Bus;
  }

  return (
    <div className="space-y-6">
      {/* Always Display Chosen Travel Mode & Staying Hotel */}
      <Card className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-display text-lg font-bold text-ink">
            Chosen Travel Mode & Staying Hotel
          </h2>
          <span className="rounded-full border border-emerald-800/30 bg-emerald-900/15 px-3 py-1 text-xs font-bold text-emerald-950">
            Total Package: ₹{totalBookingInr.toLocaleString("en-IN")}
          </span>
        </div>

        <div className="grid gap-4 md:grid-cols-2">
          {/* Chosen Travel Mode Card */}
          <div className="flex overflow-hidden rounded-xl border border-white/60 bg-white/15 ring-1 ring-slate-950/10">
            {chosenTravel.imageUrl && (
              <img
                src={chosenTravel.imageUrl}
                alt={chosenTravel.title}
                className="h-auto w-28 shrink-0 object-cover sm:w-32"
              />
            )}
            <div className="flex flex-1 flex-col justify-between p-3.5 text-xs">
              <div>
                <span className="inline-flex items-center gap-1 rounded-full bg-emerald-900/15 px-2 py-0.5 text-[10px] font-bold uppercase text-emerald-950">
                  <TravelModeIcon className="h-3 w-3" />
                  {chosenTravel.mode}
                </span>
                <p className="mt-1.5 text-sm font-bold text-ink">{chosenTravel.title}</p>
                <p className="mt-0.5 text-ink-muted">{chosenTravel.subtitle || "Direct Intercity Service"}</p>
              </div>
              <div className="mt-2 flex items-center justify-between border-t border-white/40 pt-2">
                <span className="font-bold text-emerald-950">
                  ₹{chosenTravel.priceInr.toLocaleString("en-IN")}
                </span>
                <span className="font-medium text-ink-muted">{chosenTravel.duration || "Scheduled"}</span>
              </div>
            </div>
          </div>

          {/* Chosen Hotel Card */}
          <div className="flex overflow-hidden rounded-xl border border-white/60 bg-white/15 ring-1 ring-slate-950/10">
            {chosenHotel.imageUrl && (
              <img
                src={chosenHotel.imageUrl}
                alt={chosenHotel.name}
                className="h-auto w-28 shrink-0 object-cover sm:w-32"
              />
            )}
            <div className="flex flex-1 flex-col justify-between p-3.5 text-xs">
              <div>
                <span className="inline-flex items-center gap-1 rounded-full bg-emerald-900/15 px-2 py-0.5 text-[10px] font-bold uppercase text-emerald-950">
                  <Hotel className="h-3 w-3" />
                  STAYING HOTEL ({nights} NIGHT{nights > 1 ? "S" : ""})
                </span>
                <p className="mt-1.5 text-sm font-bold text-ink">{chosenHotel.name}</p>
                <p className="mt-0.5 text-ink-muted">{chosenHotel.tier || `${trip.destination} Central`}</p>
              </div>
              <div className="mt-2 flex items-center justify-between border-t border-white/40 pt-2">
                <span className="font-bold text-emerald-950">
                  ₹{(chosenHotel.nightlyInr * nights).toLocaleString("en-IN")} total
                </span>
                <span className="font-medium text-ink-muted">
                  ₹{chosenHotel.nightlyInr.toLocaleString("en-IN")}/night
                </span>
              </div>
            </div>
          </div>
        </div>
      </Card>

      {/* Booking Execution Flow (launched after Approve Itinerary or if ticket already issued) */}
      {(executionLaunched || issuedTicket) && (
        <>
          {stage === "form" && (
            <Card className="space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/40 pb-3">
                <div>
                  <h2 className="font-display text-lg font-bold text-ink">
                    Passenger & Hotel Guest Booking Form
                  </h2>
                  <p className="text-xs text-ink-muted">
                    Enter real-life traveller & guest details. Saved securely to our PostgreSQL catalog DB for {chosenTravel.mode} & hotel ticketing.
                  </p>
                </div>
                <span className="rounded-full bg-emerald-900/15 px-3 py-1 text-xs font-bold text-emerald-950">
                  Step 1 of 2 • Traveller Details
                </span>
              </div>

              {(formError || saveAndCreateOrderMutation.error) && (
                <ErrorState
                  title="Check Booking Form"
                  message={
                    formError ||
                    (saveAndCreateOrderMutation.error as Error)?.message ||
                    "Failed to save booking form"
                  }
                />
              )}

              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                <div className="flex flex-col gap-1">
                  <label htmlFor="bk-name" className="text-xs font-bold text-ink">
                    Full Name (as per Govt. ID) *
                  </label>
                  <input
                    id="bk-name"
                    type="text"
                    value={formState.full_name}
                    onChange={(e) => setFormState({ ...formState, full_name: e.target.value })}
                    placeholder="e.g. Siddharth Sharma"
                    className="rounded-lg border border-white/60 bg-white/40 px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none"
                  />
                </div>

                <div className="flex flex-col gap-1">
                  <label htmlFor="bk-age" className="text-xs font-bold text-ink">
                    Age *
                  </label>
                  <input
                    id="bk-age"
                    type="number"
                    min={1}
                    max={120}
                    value={formState.age}
                    onChange={(e) => setFormState({ ...formState, age: Number(e.target.value) || 25 })}
                    className="rounded-lg border border-white/60 bg-white/40 px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none"
                  />
                </div>

                <div className="flex flex-col gap-1">
                  <label htmlFor="bk-gender" className="text-xs font-bold text-ink">
                    Gender *
                  </label>
                  <select
                    id="bk-gender"
                    value={formState.gender}
                    onChange={(e) => setFormState({ ...formState, gender: e.target.value })}
                    className="rounded-lg border border-white/60 bg-white/40 px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none"
                  >
                    <option value="Male">Male</option>
                    <option value="Female">Female</option>
                    <option value="Non-Binary">Non-Binary</option>
                    <option value="Prefer not to say">Prefer not to say</option>
                  </select>
                </div>

                <div className="flex flex-col gap-1">
                  <label htmlFor="bk-idtype" className="text-xs font-bold text-ink">
                    ID Proof Type *
                  </label>
                  <select
                    id="bk-idtype"
                    value={formState.id_type}
                    onChange={(e) => setFormState({ ...formState, id_type: e.target.value })}
                    className="rounded-lg border border-white/60 bg-white/40 px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none"
                  >
                    <option value="Aadhaar">Aadhaar Card</option>
                    <option value="Passport">Indian Passport</option>
                    <option value="PAN Card">PAN Card</option>
                    <option value="Driving License">Driving License</option>
                  </select>
                </div>

                <div className="flex flex-col gap-1">
                  <label htmlFor="bk-idnum" className="text-xs font-bold text-ink">
                    ID Number *
                  </label>
                  <input
                    id="bk-idnum"
                    type="text"
                    value={formState.id_number}
                    onChange={(e) => setFormState({ ...formState, id_number: e.target.value })}
                    placeholder="e.g. 4829 1940 3312"
                    className="rounded-lg border border-white/60 bg-white/40 px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none"
                  />
                </div>

                <div className="flex flex-col gap-1">
                  <label htmlFor="bk-phone" className="text-xs font-bold text-ink">
                    Mobile Number *
                  </label>
                  <input
                    id="bk-phone"
                    type="tel"
                    value={formState.phone}
                    onChange={(e) => setFormState({ ...formState, phone: e.target.value })}
                    placeholder="+91 98765 43210"
                    className="rounded-lg border border-white/60 bg-white/40 px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none"
                  />
                </div>

                <div className="flex flex-col gap-1">
                  <label htmlFor="bk-email" className="text-xs font-bold text-ink">
                    Email Address (for E-Ticket) *
                  </label>
                  <input
                    id="bk-email"
                    type="email"
                    value={formState.email}
                    onChange={(e) => setFormState({ ...formState, email: e.target.value })}
                    placeholder="traveller@example.com"
                    className="rounded-lg border border-white/60 bg-white/40 px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none"
                  />
                </div>

                <div className="flex flex-col gap-1">
                  <label htmlFor="bk-seat" className="text-xs font-bold text-ink">
                    {(() => {
                      if (chosenTravel.mode === "RAIL") return "Berth / Seat Preference";
                      if (chosenTravel.mode === "BUS") return "Sleeper / Seat Deck";
                      return "Flight Seat Preference";
                    })()}
                  </label>
                  <select
                    id="bk-seat"
                    value={formState.seat_preference}
                    onChange={(e) => setFormState({ ...formState, seat_preference: e.target.value })}
                    className="rounded-lg border border-white/60 bg-white/40 px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none"
                  >
                    <option value="Window / Lower Berth">Window / Lower Berth</option>
                    <option value="Aisle / Side Lower">Aisle / Side Lower</option>
                    <option value="Upper Deck / Upper Berth">Upper Deck / Upper Berth</option>
                    <option value="Extra Legroom / Front Row">Extra Legroom / Front Row</option>
                  </select>
                </div>

                <div className="flex flex-col gap-1">
                  <label htmlFor="bk-meal" className="text-xs font-bold text-ink">
                    Meal Preference
                  </label>
                  <select
                    id="bk-meal"
                    value={formState.meal_preference}
                    onChange={(e) => setFormState({ ...formState, meal_preference: e.target.value })}
                    className="rounded-lg border border-white/60 bg-white/40 px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none"
                  >
                    <option value="Veg Standard">Veg Standard</option>
                    <option value="Non-Veg">Non-Veg</option>
                    <option value="Jain Meal">Jain Meal</option>
                    <option value="No Onboard Meal">No Onboard Meal</option>
                  </select>
                </div>

                <div className="flex flex-col gap-1">
                  <label htmlFor="bk-room" className="text-xs font-bold text-ink">
                    Hotel Room Preference
                  </label>
                  <select
                    id="bk-room"
                    value={formState.room_preference}
                    onChange={(e) => setFormState({ ...formState, room_preference: e.target.value })}
                    className="rounded-lg border border-white/60 bg-white/40 px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none"
                  >
                    <option value="Deluxe King Room (Breakfast Included)">Deluxe King Room (Breakfast Included)</option>
                    <option value="Twin Bed Standard Room">Twin Bed Standard Room</option>
                    <option value="Executive Suite">Executive Suite</option>
                  </select>
                </div>

                <div className="flex flex-col gap-1">
                  <label htmlFor="bk-checkin" className="text-xs font-bold text-ink">
                    Expected Check-in Time
                  </label>
                  <select
                    id="bk-checkin"
                    value={formState.check_in_time}
                    onChange={(e) => setFormState({ ...formState, check_in_time: e.target.value })}
                    className="rounded-lg border border-white/60 bg-white/40 px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none"
                  >
                    <option value="12:00 (Early Check-in)">12:00 (Early Check-in)</option>
                    <option value="14:00 (Standard)">14:00 (Standard)</option>
                    <option value="18:00 (Evening)">18:00 (Evening)</option>
                    <option value="21:00 (Late Night)">21:00 (Late Night)</option>
                  </select>
                </div>

                <div className="flex flex-col gap-1 sm:col-span-2 lg:col-span-1">
                  <label htmlFor="bk-notes" className="text-xs font-bold text-ink">
                    Special Requests (Optional)
                  </label>
                  <input
                    id="bk-notes"
                    type="text"
                    value={formState.special_requests}
                    onChange={(e) => setFormState({ ...formState, special_requests: e.target.value })}
                    placeholder="High floor, airport pickup, etc."
                    className="rounded-lg border border-white/60 bg-white/40 px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none"
                  />
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 border-t border-white/40 pt-4">
                <Button variant="secondary" onClick={onBackToReview}>
                  <ArrowLeft className="h-4 w-4" />
                  Go Back
                </Button>
                <Button
                  variant="primary"
                  disabled={saveAndCreateOrderMutation.isPending}
                  onClick={handleContinueToPayment}
                >
                  {saveAndCreateOrderMutation.isPending ? "Saving & Opening Razorpay..." : "Continue to Razorpay"}
                  <ArrowRight className="h-4 w-4" />
                </Button>
              </div>
            </Card>
          )}

          {stage === "razorpay" && razorpayOrder && (
            <Card className="space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/40 pb-4">
                <div className="flex items-center gap-2.5">
                  <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-sky-900 text-white">
                    <CreditCard className="h-5 w-5" />
                  </div>
                  <div>
                    <h2 className="font-display text-lg font-bold text-ink">
                      Razorpay Test-Mode Checkout
                    </h2>
                    <p className="text-xs text-ink-muted">
                      Order ID: <span className="font-mono font-semibold">{razorpayOrder.order_id}</span> • Key:{" "}
                      <span className="font-mono font-semibold">{razorpayOrder.key_id}</span>
                    </p>
                  </div>
                </div>
                <span className="inline-flex items-center gap-1 rounded-full bg-amber-900/15 px-3 py-1 text-xs font-bold text-amber-950">
                  <ShieldCheck className="h-3.5 w-3.5" />
                  Sandbox Mode (No Real Money)
                </span>
              </div>

              {makePaymentMutation.error && (
                <ErrorState
                  title="Payment Failed"
                  message={(makePaymentMutation.error as Error).message}
                />
              )}

              <div className="grid gap-4 md:grid-cols-2">
                <div className="space-y-2 rounded-xl border border-white/60 bg-white/15 p-4 text-xs">
                  <p className="font-bold uppercase tracking-wider text-ink-muted">Fare Breakdown</p>
                  <div className="flex justify-between">
                    <span>{chosenTravel.title}</span>
                    <span className="font-bold">₹{chosenTravel.priceInr.toLocaleString("en-IN")}</span>
                  </div>
                  <div className="flex justify-between">
                    <span>
                      {chosenHotel.name} ({nights} night{nights > 1 ? "s" : ""})
                    </span>
                    <span className="font-bold">
                      ₹{(chosenHotel.nightlyInr * nights).toLocaleString("en-IN")}
                    </span>
                  </div>
                  <div className="flex justify-between border-t border-white/40 pt-2 text-sm font-bold text-emerald-950">
                    <span>Total Payable</span>
                    <span>₹{razorpayOrder.amount_inr.toLocaleString("en-IN")}</span>
                  </div>
                </div>

                <div className="space-y-2 rounded-xl border border-white/60 bg-white/15 p-4 text-xs">
                  <p className="font-bold uppercase tracking-wider text-ink-muted">Select Payment Method</p>
                  {["UPI (Razorpay Test)", "Credit / Debit Card (Test)", "Netbanking (Test)"].map((m) => (
                    <label key={m} className="flex cursor-pointer items-center gap-2 rounded-lg border border-white/50 bg-white/25 px-3 py-2">
                      <input
                        type="radio"
                        name="rzp_method"
                        checked={paymentMethod === m}
                        onChange={() => setPaymentMethod(m)}
                      />
                      <span className="font-semibold text-ink">{m}</span>
                    </label>
                  ))}
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 border-t border-white/40 pt-4">
                <Button variant="secondary" onClick={() => setStage("form")}>
                  <ArrowLeft className="h-4 w-4" />
                  Go Back
                </Button>
                <Button
                  variant="primary"
                  disabled={makePaymentMutation.isPending}
                  onClick={() => makePaymentMutation.mutate()}
                >
                  <CheckCircle2 className="h-4 w-4" />
                  {makePaymentMutation.isPending
                    ? "Issuing Travel & Hotel Tickets..."
                    : `Make Payment (₹${razorpayOrder.amount_inr.toLocaleString("en-IN")})`}
                </Button>
              </div>
            </Card>
          )}

          {stage === "tickets" && issuedTicket && (
            <Card className="space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/40 pb-4">
                <div className="flex items-center gap-2.5">
                  <CheckCircle2 className="h-6 w-6 text-emerald-900" />
                  <div>
                    <h2 className="font-display text-xl font-bold text-ink">
                      Booking Confirmed & Tickets Issued
                    </h2>
                    <p className="text-xs text-ink-muted">
                      Razorpay Payment ID:{" "}
                      <span className="font-mono font-bold">{issuedTicket.razorpay_payment_id}</span> • Mode:{" "}
                      {issuedTicket.provider_execution_mode}
                    </p>
                  </div>
                </div>
                <Button
                  variant="primary"
                  size="sm"
                  onClick={() =>
                    downloadJsonFile(
                      `travel-genie-booking-pack-${trip.trip_id.slice(0, 8)}.json`,
                      issuedTicket
                    )
                  }
                >
                  <Download className="h-4 w-4" />
                  Download Complete Pack
                </Button>
              </div>

              <div className="grid gap-5 lg:grid-cols-2">
                {/* Real-life Travel E-Ticket */}
                <div className="space-y-3 rounded-2xl border border-white/60 bg-white/15 p-5 ring-1 ring-slate-950/15">
                  <div className="flex items-center justify-between border-b border-white/40 pb-3">
                    <div className="flex items-center gap-2">
                      <Ticket className="h-5 w-5 text-emerald-900" />
                      <div>
                        <p className="text-sm font-bold text-ink">
                          {formatTicketField(issuedTicket.travel_ticket.ticket_type, "Travel E-Ticket")}
                        </p>
                        <p className="font-mono text-xs font-bold text-emerald-950">
                          PNR / Ticket: {issuedTicket.travel_pnr}
                        </p>
                      </div>
                    </div>
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() =>
                        downloadJsonFile(
                          `travel-ticket-${issuedTicket.travel_pnr}.json`,
                          issuedTicket.travel_ticket
                        )
                      }
                    >
                      <Download className="h-3.5 w-3.5" />
                      Ticket
                    </Button>
                  </div>
                  <dl className="grid grid-cols-2 gap-2.5 text-xs">
                    {Object.entries(issuedTicket.travel_ticket)
                      .filter(([k]) => k !== "ticket_type" && k !== "issued_at")
                      .map(([key, val]) => (
                        <div key={key}>
                          <dt className="text-[10px] font-bold uppercase tracking-wider text-ink-muted">
                            {key.replaceAll("_", " ")}
                          </dt>
                          <dd className="font-semibold text-ink">{formatTicketField(val)}</dd>
                        </div>
                      ))}
                  </dl>
                </div>

                {/* Real-life Hotel Confirmation Voucher */}
                <div className="space-y-3 rounded-2xl border border-white/60 bg-white/15 p-5 ring-1 ring-slate-950/15">
                  <div className="flex items-center justify-between border-b border-white/40 pb-3">
                    <div className="flex items-center gap-2">
                      <Building2 className="h-5 w-5 text-emerald-900" />
                      <div>
                        <p className="text-sm font-bold text-ink">
                          {formatTicketField(issuedTicket.hotel_voucher.voucher_type, "Hotel Voucher")}
                        </p>
                        <p className="font-mono text-xs font-bold text-emerald-950">
                          Confirmation: {issuedTicket.hotel_confirmation_code}
                        </p>
                      </div>
                    </div>
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() =>
                        downloadJsonFile(
                          `hotel-voucher-${issuedTicket.hotel_confirmation_code}.json`,
                          issuedTicket.hotel_voucher
                        )
                      }
                    >
                      <Download className="h-3.5 w-3.5" />
                      Voucher
                    </Button>
                  </div>
                  <dl className="grid grid-cols-2 gap-2.5 text-xs">
                    {Object.entries(issuedTicket.hotel_voucher)
                      .filter(([k]) => k !== "voucher_type" && k !== "issued_at")
                      .map(([key, val]) => (
                        <div key={key}>
                          <dt className="text-[10px] font-bold uppercase tracking-wider text-ink-muted">
                            {key.replaceAll("_", " ")}
                          </dt>
                          <dd className="font-semibold text-ink">{formatTicketField(val)}</dd>
                        </div>
                      ))}
                  </dl>
                </div>
              </div>

              <div className="flex items-center justify-between border-t border-white/40 pt-3 text-xs text-ink-muted">
                <span className="inline-flex items-center gap-1.5">
                  <FileText className="h-3.5 w-3.5 text-emerald-900" />
                  Saved in <code className="font-mono">travel_genie_catalog</code> PostgreSQL database.
                </span>
                <Button variant="secondary" size="sm" onClick={() => setStage("form")}>
                  Edit Passenger Details
                </Button>
              </div>
            </Card>
          )}
        </>
      )}
    </div>
  );
}
