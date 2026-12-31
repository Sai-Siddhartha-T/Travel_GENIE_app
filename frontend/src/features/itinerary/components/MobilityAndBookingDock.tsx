import { useMutation, useQuery } from "@tanstack/react-query";
import {
  Car,
  ExternalLink,
  Hotel,
  LocateFixed,
  MapPin,
  Plane,
  Search,
  Star,
  Train,
  Utensils,
} from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import {
  type IndiaFlightItem,
  type NearbyGpsFoodItem,
  getCatalogFood,
  getCatalogHotels,
  getNearbyGpsFood,
  getOfficialIndianFlights,
  searchIndiaFlights,
} from "../../../api/trips";
import { apiFetch } from "../../../api/client";
import { Button } from "../../../components/ui/Button";
import { Card } from "../../../components/ui/Card";
import { useChitragupt } from "../../chitragupt/ChitraguptProvider";
import type { ItineraryProposal, TripResponse } from "../../../types/api";
import type { RankedOptionItem } from "./DecisionIntelligencePanel";

/** Builds an Ola Web Deep Link following docs/integrations/ola-deep-links.md parameters. */
function buildOlaWebDeepLink({
  pickupName,
  dropName,
  category = "economy_sedan",
  when = "later",
}: {
  pickupName: string;
  dropName: string;
  category?: string;
  when?: "now" | "later";
}): string {
  const params = new URLSearchParams({
    utm_source: "travel_genie",
    pickup_name: pickupName,
    drop_name: dropName,
    category,
    when,
  });
  return `https://book.olacabs.com/?${params.toString()}`;
}

function formatFlightTime(iso: string): string {
  try {
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return iso.slice(11, 16) || iso;
    return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  } catch {
    return iso;
  }
}

function FlightCard({ flight }: { flight: IndiaFlightItem }) {
  const fare =
    flight.fare_paise != null
      ? `₹${Math.round(flight.fare_paise / 100).toLocaleString("en-IN")}`
      : "Check Fare";
  return (
    <div className="flex flex-col justify-between gap-2 rounded-xl border border-white/60 bg-white/15 p-3 text-xs ring-1 ring-slate-950/10">
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="font-bold text-ink">
            {flight.carrier} • {flight.flight_number}
          </p>
          <p className="mt-0.5 text-[11px] text-ink-muted">
            {flight.departure_airport} ({formatFlightTime(flight.departure_time)}) →{" "}
            {flight.arrival_airport} ({formatFlightTime(flight.arrival_time)})
          </p>
        </div>
        <span className="shrink-0 rounded-md bg-emerald-900/15 px-2 py-0.5 font-bold text-emerald-950">
          {fare}
        </span>
      </div>
      <div className="flex items-center justify-between text-[11px] text-ink-muted">
        <span>
          {flight.duration_minutes} min • {flight.stops === 0 ? "Non-stop" : `${flight.stops} stop(s)`}
        </span>
        <span className="text-[10px] font-semibold uppercase text-ink-muted">{flight.source}</span>
      </div>
    </div>
  );
}

export function MobilityAndBookingDock({
  trip,
  proposal,
}: {
  trip: TripResponse;
  proposal?: ItineraryProposal | null;
  transportOptions?: RankedOptionItem[];
  hotels?: RankedOptionItem[];
  restaurants?: RankedOptionItem[];
  isFetchingTransport?: boolean;
  isFetchingHotels?: boolean;
  isFetchingRestaurants?: boolean;
  onRefreshTransport?: () => void;
  onRefreshHotels?: () => void;
  onRefreshRestaurants?: () => void;
}) {
  const { olaRideCommand, reportScreenState, lastUIControlEvent } = useChitragupt();
  const olaCardRef = useRef<HTMLDivElement | null>(null);
  const [pickupHome, setPickupHome] = useState(`Home, ${trip.origin || trip.destination}`);
  const [dropDest, setDropDest] = useState("");
  const [olaCategory, setOlaCategory] = useState("economy_sedan");
  const [olaWhen, setOlaWhen] = useState<"now" | "later">("later");
  const [olaHighlight, setOlaHighlight] = useState(false);
  const [pickupTime, setPickupTime] = useState("06:30");
  const [olaConfirmed, setOlaConfirmed] = useState(true);

  // Sync live Ola ride commands from Chitragupt (voice/text -> auto-fill + focus ring)
  useEffect(() => {
    if (!olaRideCommand) return;
    if (olaRideCommand.pickup_name) setPickupHome(olaRideCommand.pickup_name);
    if (olaRideCommand.drop_name != null) setDropDest(olaRideCommand.drop_name);
    if (olaRideCommand.category) setOlaCategory(olaRideCommand.category);
    if (olaRideCommand.when === "now" || olaRideCommand.when === "later") {
      setOlaWhen(olaRideCommand.when);
    }
    setOlaHighlight(true);
    setOlaConfirmed(Boolean(olaRideCommand.confirmed));
    window.setTimeout(() => {
      olaCardRef.current?.scrollIntoView({ behavior: "smooth", block: "center" });
    }, 120);
    const timer = window.setTimeout(() => setOlaHighlight(false), 6500);
    return () => window.clearTimeout(timer);
  }, [olaRideCommand]);
  const [flightDir, setFlightDir] = useState<"outbound" | "return" | "custom">("outbound");
  const [customOrigin, setCustomOrigin] = useState(trip.origin || "Delhi");
  const [customDest, setCustomDest] = useState(trip.destination || "Goa");
  const [customDate, setCustomDate] = useState(trip.departure_date);

  const [gpsLoading, setGpsLoading] = useState(false);
  const [gpsError, setGpsError] = useState<string | null>(null);
  const [gpsFoodItems, setGpsFoodItems] = useState<NearbyGpsFoodItem[] | null>(null);
  const [gpsCoords, setGpsCoords] = useState<{ lat: number; lng: number; accuracy: number } | null>(null);

  // Report live Ola & Mobility state (strictly PII-free)
  useEffect(() => {
    reportScreenState({
      ola_state: {
        pickup_name: pickupHome,
        drop_name: dropDest,
        category: olaCategory,
        when: olaWhen,
      },
    });
  }, [dropDest, olaCategory, olaWhen, pickupHome, reportScreenState]);

  useEffect(() => {
    if (!lastUIControlEvent) return;
    const { action } = lastUIControlEvent;
    const p = action.payload ?? {};
    if (action.type === "patch_screen_form") {
      const fk = String(p.field ?? "");
      if (fk === "ola_pickup") setPickupHome(String(p.value ?? ""));
      else if (fk === "ola_drop") setDropDest(String(p.value ?? ""));
      else if (fk === "ola_category") setOlaCategory(String(p.value ?? "economy_sedan"));
      else if (fk === "ola_when") setOlaWhen(p.value === "now" ? "now" : "later");
      else if (fk === "ola_pickup_time") setPickupTime(String(p.value ?? "06:30"));
      else if (fk === "flight_search_query") {
        const q = String(p.value ?? "").trim().toLowerCase();
        if (q === "return" || q === "inbound") setFlightDir("return");
        else if (q === "outbound" || q === "departure") setFlightDir("outbound");
        else {
          setFlightDir("custom");
          if (q) setCustomDest(String(p.value ?? "").trim());
        }
      }
    } else if (action.type === "trigger_ui_control") {
      if (p.control === "focus_ola_card") {
        setOlaHighlight(true);
        olaCardRef.current?.scrollIntoView({ behavior: "smooth", block: "center" });
      } else if (p.control === "gps_nearby_food") {
        handleFindPlacesNearMe();
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lastUIControlEvent?.id]);

  const days = Math.max(
    1,
    Math.round(
      (new Date(trip.return_date).getTime() - new Date(trip.departure_date).getTime()) /
        (1000 * 60 * 60 * 24)
    ) + 1
  );
  const nights = Math.max(1, days - 1);

  // User-specified Hotel & Food budgets (from Plan & Launch localStorage or proportional trip budget)
  const userHotelBudget = useMemo(() => {
    if (typeof window !== "undefined") {
      const saved = Number(window.localStorage.getItem("tg_hotel_budget"));
      if (Number.isFinite(saved) && saved > 0) return saved;
    }
    return Math.round(Number(trip.budget || 15000) * 0.35);
  }, [trip.budget]);

  const userFoodBudget = useMemo(() => {
    if (typeof window !== "undefined") {
      const saved = Number(window.localStorage.getItem("tg_food_budget"));
      if (Number.isFinite(saved) && saved > 0) return saved;
    }
    return Math.round(Number(trip.budget || 15000) * 0.2);
  }, [trip.budget]);

  const perDayFoodBudget = Math.max(0, Math.floor(userFoodBudget / days));
  const maxNightlyHotelBudget = Math.max(1000, Math.round(userHotelBudget / nights));

  // Official 8 Indian Airlines + SerpApi Outbound / Return / Custom Flights
  const activeFlightOrigin =
    flightDir === "outbound"
      ? trip.origin || trip.destination
      : flightDir === "return"
      ? trip.destination
      : customOrigin.trim() || trip.origin || trip.destination;
  const activeFlightDest =
    flightDir === "outbound"
      ? trip.destination
      : flightDir === "return"
      ? trip.origin || trip.destination
      : customDest.trim() || trip.destination;
  const activeFlightDate =
    flightDir === "return"
      ? trip.return_date
      : flightDir === "custom"
      ? customDate
      : trip.departure_date;

  const officialAirlinesQuery = useQuery({
    queryKey: ["official-airlines", activeFlightOrigin, activeFlightDest, activeFlightDate, trip.travellers],
    queryFn: () =>
      getOfficialIndianFlights(activeFlightOrigin, activeFlightDest, activeFlightDate, trip.travellers),
    enabled: activeFlightOrigin.length >= 2 && activeFlightDest.length >= 2,
    staleTime: 5 * 60 * 1000,
  });

  const outboundFlightsQuery = useQuery({
    queryKey: ["india-flights-outbound", trip.trip_id, trip.origin, trip.destination, trip.departure_date],
    queryFn: () =>
      searchIndiaFlights(trip.origin || trip.destination, trip.destination, trip.departure_date, trip.travellers),
    enabled: Boolean(trip.origin),
    staleTime: 5 * 60 * 1000,
  });

  const returnFlightsQuery = useQuery({
    queryKey: ["india-flights-return", trip.trip_id, trip.destination, trip.origin, trip.return_date],
    queryFn: () =>
      searchIndiaFlights(trip.destination, trip.origin || trip.destination, trip.return_date, trip.travellers),
    enabled: Boolean(trip.origin),
    staleTime: 5 * 60 * 1000,
  });

  const customFlightsMutation = useMutation({
    mutationFn: () =>
      searchIndiaFlights(customOrigin.trim(), customDest.trim(), customDate, trip.travellers),
  });

  const catalogHotelsQuery = useQuery({
    queryKey: ["mobility-catalog-hotels", trip.destination],
    queryFn: () => getCatalogHotels(trip.destination),
    staleTime: 5 * 60 * 1000,
  });

  const catalogFoodQuery = useQuery({
    queryKey: ["mobility-catalog-food", trip.destination],
    queryFn: () => getCatalogFood(trip.destination),
    staleTime: 5 * 60 * 1000,
  });

  // Strictly filter hotels & food/cafes to ONLY items inside user-specified budget
  const nearbyStay = useMutation({
    mutationFn: async () => {
      if (!navigator.geolocation) throw new Error("Device location is unavailable.");
      const position = await new Promise<GeolocationPosition>((resolve, reject) =>
        navigator.geolocation.getCurrentPosition(resolve, e => reject(new Error(e.message)),
          { enableHighAccuracy: true, maximumAge: 0, timeout: 20000 }));
      return apiFetch<{name: string; distance: number; total: number | null; maps: string}[]>(
        "/api/v1/catalog/hotels/nearby", { method: "POST", body: JSON.stringify({
          lat: position.coords.latitude, lng: position.coords.longitude, check_in: trip.departure_date,
          check_out: trip.return_date, guests: trip.travellers, budget: userHotelBudget
        }) });
    }
  });

  const budgetHotels = useMemo(() => {
    const items = catalogHotelsQuery.data?.items ?? [];
    return items.filter((h) => h.nightly_inr * nights <= userHotelBudget);
  }, [catalogHotelsQuery.data, nights, userHotelBudget]);

  const budgetFoodSpots = useMemo(() => {
    const items = catalogFoodQuery.data?.items ?? [];
    return items.filter(
      (f) => Math.max(200, Math.round((f.avg_cost_for_two_inr / 2) * trip.travellers)) <= perDayFoodBudget
    );
  }, [catalogFoodQuery.data, perDayFoodBudget, trip.travellers]);

  const hotelName =
    budgetHotels[0]?.hotel_name ??
    (proposal as { hotel_origin?: { name?: string } } | null | undefined)?.hotel_origin?.name ??
    `Hotel in ${trip.destination}`;

  const customOlaUrl = dropDest.trim()
    ? buildOlaWebDeepLink({
        pickupName: pickupHome,
        dropName: dropDest.trim(),
        category: olaCategory,
        when: olaWhen,
      })
    : "";

  const airportOriginUrl = buildOlaWebDeepLink({
    pickupName: `${pickupHome} (${pickupTime})`,
    dropName: `${trip.origin} Airport / Railway Station`,
    when: "later",
  });
  const airportDestUrl = buildOlaWebDeepLink({
    pickupName: `${trip.destination} Airport / Railway Station`,
    dropName: hotelName,
    when: "later",
  });

  const activeSerpFlights =
    flightDir === "outbound"
      ? outboundFlightsQuery.data?.flights ?? []
      : flightDir === "return"
      ? returnFlightsQuery.data?.flights ?? []
      : customFlightsMutation.data?.flights ?? [];

  const handleFindPlacesNearMe = () => {
    setGpsError(null);
    setGpsFoodItems(null);
    setGpsCoords(null);
    if (typeof navigator === "undefined" || !navigator.geolocation) {
      setGpsError("GPS geolocation is not supported by your browser.");
      return;
    }
    setGpsLoading(true);
    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        try {
          const lat = pos.coords.latitude;
          const lng = pos.coords.longitude;
          setGpsCoords({ lat, lng, accuracy: pos.coords.accuracy });
          const res = await getNearbyGpsFood(lat, lng, perDayFoodBudget, trip.travellers);
          setGpsFoodItems(res.items);
        } catch (err) {
          setGpsError(err instanceof Error ? err.message : "Failed to load nearby GPS places.");
        } finally {
          setGpsLoading(false);
        }
      },
      (err) => {
        setGpsLoading(false);
        setGpsError(`Location access denied or unavailable (${err.message}).`);
      },
      { enableHighAccuracy: true, maximumAge: 0, timeout: 20000 }
    );
  };

  return (
    <div className="space-y-6">
      {/* CARD 1: Live Flights (8 Official Indian Airlines + SerpApi + Search Flights) */}
      <Card className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="flex items-center gap-2 font-display text-lg font-bold text-ink">
              <Plane className="h-5 w-5 text-emerald-900" />
              Live Flights — Official Indian Airlines & Live Search
            </h2>
            <p className="text-xs text-ink-muted">
              Click any official airline (IndiGo, Air India, Air India Express, Akasa Air, SpiceJet, Fly91, Star Air, IndiaOne Air) to book directly on their official website, or search available flights across India.
            </p>
          </div>
          <div className="flex flex-wrap gap-1.5">
            <button
              type="button"
              onClick={() => setFlightDir("outbound")}
              className={`rounded-lg px-3 py-1.5 text-xs font-bold ${
                flightDir === "outbound"
                  ? "bg-accent text-white"
                  : "border border-white/50 bg-white/25 text-ink hover:bg-white/40"
              }`}
            >
              Outbound ({trip.origin} → {trip.destination})
            </button>
            <button
              type="button"
              onClick={() => setFlightDir("return")}
              className={`rounded-lg px-3 py-1.5 text-xs font-bold ${
                flightDir === "return"
                  ? "bg-accent text-white"
                  : "border border-white/50 bg-white/25 text-ink hover:bg-white/40"
              }`}
            >
              Return ({trip.destination} → {trip.origin})
            </button>
            <button
              type="button"
              onClick={() => setFlightDir("custom")}
              className={`rounded-lg px-3 py-1.5 text-xs font-bold ${
                flightDir === "custom"
                  ? "bg-accent text-white"
                  : "border border-white/50 bg-white/25 text-ink hover:bg-white/40"
              }`}
            >
              Search Flights
            </button>
          </div>
        </div>

        {/* Search Flights Bar */}
        {flightDir === "custom" && (
          <div className="grid gap-2 rounded-xl border border-white/50 bg-white/15 p-3 sm:grid-cols-4">
            <input
              type="text"
              value={customOrigin}
              onChange={(e) => setCustomOrigin(e.target.value)}
              placeholder="Origin city (e.g. Delhi)"
              aria-label="Search flight origin"
              className="rounded-lg border border-white/60 bg-white/40 px-3 py-2 text-xs font-medium text-ink focus:outline-none"
            />
            <input
              type="text"
              value={customDest}
              onChange={(e) => setCustomDest(e.target.value)}
              placeholder="Destination city (e.g. Goa)"
              aria-label="Search flight destination"
              className="rounded-lg border border-white/60 bg-white/40 px-3 py-2 text-xs font-medium text-ink focus:outline-none"
            />
            <input
              type="date"
              value={customDate}
              onChange={(e) => setCustomDate(e.target.value)}
              aria-label="Search flight date"
              className="rounded-lg border border-white/60 bg-white/40 px-3 py-2 text-xs font-medium text-ink focus:outline-none"
            />
            <Button
              variant="primary"
              size="sm"
              onClick={() => customFlightsMutation.mutate()}
              disabled={customFlightsMutation.isPending}
            >
              <Search className="h-3.5 w-3.5" />
              {customFlightsMutation.isPending ? "Searching..." : "Search Flights"}
            </Button>
          </div>
        )}

        {/* Official 8 Indian Airlines Direct Booking Grid */}
        <div className="space-y-2">
          <p className="text-xs font-bold uppercase tracking-wider text-ink-muted">
            Official Airlines ({activeFlightOrigin} → {activeFlightDest} • {activeFlightDate})
          </p>
          <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
            {(officialAirlinesQuery.data?.items ?? []).map((a) => (
              <a
                key={a.flight_number}
                href={a.official_booking_url}
                target="_blank"
                rel="noopener noreferrer"
                className="group flex flex-col justify-between gap-2 rounded-xl border border-white/60 bg-white/15 p-3 text-xs ring-1 ring-slate-950/10 transition-all hover:border-accent hover:bg-white/30"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="font-bold text-ink">{a.airline}</p>
                    <p className="text-[11px] font-medium text-ink-muted">
                      {a.flight_number} • {a.origin_iata} → {a.destination_iata}
                    </p>
                  </div>
                  <ExternalLink className="h-3.5 w-3.5 shrink-0 text-emerald-900 opacity-75 group-hover:opacity-100" />
                </div>
                <div className="flex items-center justify-between text-[11px] text-ink-muted">
                  <span>
                    {a.departure_time} – {a.arrival_time} ({a.duration_label})
                  </span>
                  <span>{a.stops === 0 ? "Non-stop" : "1 stop"}</span>
                </div>
                <div className="flex items-center justify-between border-t border-white/40 pt-2">
                  <span className="font-bold text-emerald-950">
                    ₹{a.total_fare_inr.toLocaleString("en-IN")}
                  </span>
                  <span className="text-[10px] font-bold text-emerald-900">
                    Book Official Site →
                  </span>
                </div>
              </a>
            ))}
          </div>
        </div>

        {/* SerpApi Google Flights Results */}
        <div className="space-y-2 border-t border-white/40 pt-3">
          <p className="text-xs font-bold uppercase tracking-wider text-ink-muted">
            Live Flight Feed
          </p>
          {activeSerpFlights.length > 0 ? (
            <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
              {activeSerpFlights.slice(0, 6).map((f) => (
                <FlightCard key={f.candidate_id} flight={f} />
              ))}
            </div>
          ) : (
            <p className="text-xs text-ink-muted">
              {outboundFlightsQuery.isLoading || customFlightsMutation.isPending
                ? "Checking live flight options..."
                : "Use Search Flights above or pick any of the 8 official Indian airlines above to book directly."}
            </p>
          )}
        </div>
      </Card>

      {/* CARD 2: Railways (IRCTC Trains) */}
      <Card className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="flex items-center gap-2 font-display text-lg font-bold text-ink">
              <Train className="h-5 w-5 text-emerald-900" />
              Railways (IRCTC Trains) — {trip.origin ? `${trip.origin} → ${trip.destination}` : trip.destination}
            </h2>
            <p className="text-xs text-ink-muted">
              Journey on {trip.departure_date} for {trip.travellers} traveller(s).
              Enter these stations and date on IRCTC, then select a train class to see current berth availability and fare.
            </p>
          </div>
          <a href="https://www.irctc.co.in/nget/train-search" target="_blank" rel="noopener noreferrer"
             className="rounded-lg bg-emerald-900 px-4 py-2 text-sm font-bold text-white hover:bg-emerald-800">
            Search trains on IRCTC ↗
          </a>
        </div>
        {Boolean(trip.origin && trip.origin.trim().toLowerCase() === "hyderabad" && trip.destination.trim().toLowerCase() === "pune") && (
          <div>
            <h3 className="font-semibold">Scheduled trains for {trip.departure_date}</h3>
            <p className="mb-3 text-xs text-ink-muted">Selected timetable services · times in IST. Check current seats on IRCTC.</p>
            <div className="grid gap-3 sm:grid-cols-3">
              {[
                { number: "11020", name: "Konark Express", from: "Secunderabad Jn", time: "11:00 → 23:35" },
                { number: "12026", name: "Pune Shatabdi", from: "Hyderabad Deccan", time: "14:40 → 23:10", skipsTuesday: true },
                { number: "12702", name: "Hussainsagar SF", from: "Hyderabad Deccan", time: "14:55 → 00:45 (+1 day)" },
              ].filter(train => !train.skipsTuesday || new Date(trip.departure_date + "T00:00:00Z").getUTCDay() !== 2).map(train => (
                <a key={train.number} href="https://www.irctc.co.in/nget/train-search" target="_blank" rel="noopener noreferrer"
                   className="rounded-xl border border-emerald-900/20 p-3 hover:border-emerald-800">
                  <strong>{train.number} · {train.name}</strong>
                  <p className="text-sm">{train.from} → Pune Jn</p>
                  <p className="text-sm">{train.time}</p>
                  <span className="text-xs underline">Check seats on IRCTC ↗</span>
                </a>
              ))}
            </div>
            <a className="text-xs underline" href="https://www.ixigo.com/by-train-rail/hyderabad-to-pune-by-train" target="_blank" rel="noopener noreferrer">Timetable source · ixigo</a>
          </div>
        )}
      </Card>

      {/* CARD 3: Recommended Hotels (Strictly Inside User Budget) */}
      <Card className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="flex items-center gap-2 font-display text-lg font-bold text-ink">
              <Hotel className="h-5 w-5 text-emerald-900" />
              Recommended Hotels in {trip.destination}
            </h2>
            <p className="text-xs text-ink-muted">
              Showing only stays inside your hotel budget of ₹{userHotelBudget.toLocaleString("en-IN")} ({nights} night{nights > 1 ? "s" : ""}, up to ₹{maxNightlyHotelBudget.toLocaleString("en-IN")}/night).
            </p>
          </div>
          <span className="rounded-full bg-emerald-900/15 px-3 py-1 text-xs font-bold text-emerald-950">
            {budgetHotels.length} Within Budget
          </span>
        </div>

        <Button variant="primary" size="sm" onClick={() => nearbyStay.mutate()} disabled={nearbyStay.isPending}>
          <LocateFixed className="h-4 w-4" /> {nearbyStay.isPending ? "Finding nearby stays…" : "Find Hotels Near Me"}
        </Button>
        {nearbyStay.isError && <p role="alert">Nearby hotel search failed: {nearbyStay.error.message}</p>}
        {nearbyStay.data && <section aria-live="polite">
          <h3 className="font-semibold">Stays within 4 km of you</h3>
          {!nearbyStay.data.length && <p>No matching stays returned for this search.</p>}
          <div className="mt-2 grid gap-2 sm:grid-cols-2">
            {nearbyStay.data.map(h => <a key={h.maps} href={h.maps} target="_blank" rel="noopener noreferrer"
              className="rounded-xl border border-emerald-900/20 p-3 text-sm hover:border-emerald-800">
              <strong>{h.name}</strong> · {h.distance} km
              <p>{h.total === null ? "Rate and availability unconfirmed" : `Estimated ₹${h.total.toLocaleString("en-IN")} for the stay`}</p>
              <span className="underline">Open Google Maps ↗</span>
            </a>)}
          </div>
        </section>}
        {budgetHotels.length === 0 ? (
          <p className="rounded-xl border border-amber-600/30 bg-amber-500/10 p-3 text-xs font-semibold text-amber-950">
            No hotels in {trip.destination} fit under ₹{userHotelBudget.toLocaleString("en-IN")} for {nights} nights. Adjust your Staying Hotel Budget in Plan & Launch to unlock stays.
          </p>
        ) : (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {budgetHotels.map((h) => (
              <div
                key={h.id}
                className="overflow-hidden rounded-xl border border-white/60 bg-white/15 text-xs ring-1 ring-slate-950/10"
              >
                <img src={h.image_url} alt={h.hotel_name} loading="lazy" decoding="async" className="h-28 w-full object-cover" />
                <div className="space-y-1 p-3">
                  <div className="flex items-start justify-between gap-2">
                    <p className="font-bold text-ink">{h.hotel_name}</p>
                    <span className="inline-flex shrink-0 items-center gap-0.5 text-[11px] font-bold text-amber-800">
                      <Star className="h-3 w-3 fill-amber-500 text-amber-500" />
                      {h.star_rating}/5
                    </span>
                  </div>
                  <p className="text-[11px] text-ink-muted">
                    {h.tier.toUpperCase()} • {h.neighbourhood}
                  </p>
                  <p className="text-[11px] text-ink-muted">{h.description}</p>
                  <p className="pt-1 font-bold text-emerald-950">
                    ₹{(h.nightly_inr * nights).toLocaleString("en-IN")} total (₹{h.nightly_inr.toLocaleString("en-IN")}/night)
                  </p>
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* CARD 4: Cafes & Restaurants in <destination> (Budget-Filtered + Find Places Near Me GPS) */}
      <Card className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="flex items-center gap-2 font-display text-lg font-bold text-ink">
              <Utensils className="h-5 w-5 text-emerald-900" />
              Cafes & Restaurants in {trip.destination}
            </h2>
            <p className="text-xs text-ink-muted">
              Daily food budget of ₹{perDayFoodBudget.toLocaleString("en-IN")}/day ({trip.travellers} pax).
            </p>
          </div>
          <Button
            variant="primary"
            size="sm"
            onClick={handleFindPlacesNearMe}
            disabled={gpsLoading}
          >
            <LocateFixed className="h-3.5 w-3.5" />
            {gpsLoading ? "Locating via GPS..." : "Find Places Near Me"}
          </Button>
        </div>

        {gpsError && (
          <p className="rounded-xl border border-amber-600/30 bg-amber-500/10 p-3 text-xs font-semibold text-amber-950">
            {gpsError}
          </p>
        )}

        {gpsFoodItems && (
          <div className="space-y-2 rounded-xl border border-emerald-900/25 bg-emerald-900/10 p-3.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="flex items-center gap-1.5 text-xs font-bold text-emerald-950">
                <MapPin className="h-3.5 w-3.5" />
                Cafés & restaurants within 4 km of you
              </p>
              {gpsCoords && (
                <span className="font-mono text-[11px] text-ink-muted">
                  Device accuracy ±{Math.round(gpsCoords.accuracy)} m
                </span>
              )}
            </div>
            {gpsFoodItems.length === 0 ? (
              <p className="text-xs text-ink-muted">
                No eligible café or restaurant returned within 4 km for the group budget of ₹{perDayFoodBudget.toLocaleString("en-IN")}/day.
              </p>
            ) : (
              <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
                {gpsFoodItems.map((g) => (
                  <a
                    key={g.id}
                    href={g.maps_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="flex flex-col justify-between gap-1 rounded-xl border border-white/60 bg-white/25 p-3 text-xs hover:border-accent"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <p className="font-bold text-ink">{g.name}</p>
                      <span className="shrink-0 font-bold text-emerald-950">{g.distance_km} km</span>
                    </div>
                    <p className="text-[11px] text-ink-muted">
                      {g.category} • {g.source}
                    </p>
                    <p className="text-[11px] text-ink-muted">{g.address}</p>
                    <div className="flex items-center justify-between pt-1">
                      <span className="font-bold text-emerald-950">
                        {g.estimated_daily_inr == null ? "Price unavailable · check the menu" : `~₹${g.estimated_daily_inr.toLocaleString("en-IN")} per group meal`}
                      </span>
                      <span className="text-[10px] font-bold text-emerald-900">Open Maps →</span>
                    </div>
                  </a>
                ))}
              </div>
            )}
          </div>
        )}

        {budgetFoodSpots.length === 0 ? (
          <p className="rounded-xl border border-amber-600/30 bg-amber-500/10 p-3 text-xs font-semibold text-amber-950">
            No cafes in {trip.destination} fit under ₹{perDayFoodBudget.toLocaleString("en-IN")}/day. Increase your Food Budget to see recommendations.
          </p>
        ) : (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {budgetFoodSpots.map((f) => {
              const estDaily = Math.max(200, Math.round((f.avg_cost_for_two_inr / 2) * trip.travellers));
              return (
                <a
                  key={f.id}
                  href={f.source_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="overflow-hidden rounded-xl border border-white/60 bg-white/15 text-xs ring-1 ring-slate-950/10 transition-all hover:border-accent"
                >
                  <img src={f.image_url} alt={f.name} loading="lazy" decoding="async" className="h-24 w-full object-cover" />
                  <div className="space-y-1 p-3">
                    <div className="flex items-start justify-between gap-2">
                      <p className="font-bold text-ink">{f.name}</p>
                      <span className="inline-flex shrink-0 items-center gap-0.5 text-[11px] font-bold text-amber-800">
                        <Star className="h-3 w-3 fill-amber-500 text-amber-500" />
                        {f.rating.toFixed(1)}/5
                      </span>
                    </div>
                    <p className="text-[11px] text-ink-muted">
                      {f.category} • {f.signature_dish}
                    </p>
                    <p className="text-[11px] text-ink-muted">{f.neighbourhood}</p>
                    <div className="flex items-center justify-between pt-1">
                      <span className="font-bold text-emerald-950">
                        ~₹{estDaily.toLocaleString("en-IN")}/day
                      </span>
                      {f.review_count && (
                        <span className="text-[10px] text-ink-muted">
                          {f.review_count.toLocaleString("en-IN")} reviews
                        </span>
                      )}
                    </div>
                  </div>
                </a>
              );
            })}
          </div>
        )}
      </Card>

      {/* CARD 5: Ola Cab */}
      <div
        ref={olaCardRef}
        id="ola-cab-booking-card"
        className={`rounded-2xl transition-all duration-300 ${
          olaHighlight ? "ring-2 ring-emerald-500 ring-offset-2 ring-offset-transparent shadow-lg shadow-emerald-500/20" : ""
        }`}
      >
      <Card className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="flex items-center gap-2 font-display text-lg font-bold text-ink">
              <Car className="h-5 w-5 text-emerald-900" />
              Ola Cab — Door-to-Door Airport, Station & Hotel Transfers
            </h2>
            <p className="text-xs text-ink-muted">
              Set your pickup & destination directly, or tell Chitragupt &ldquo;Book Ola to Charminar&rdquo;.
            </p>
          </div>
          <label className="inline-flex cursor-pointer items-center gap-1.5 text-xs font-semibold text-ink">
            <input
              type="checkbox"
              checked={olaConfirmed}
              onChange={(e) => setOlaConfirmed(e.target.checked)}
              className="rounded border-border"
            />
            Transfer details confirmed
          </label>
        </div>

        {olaRideCommand && !olaRideCommand.confirmed && (
          <div className="rounded-xl border border-amber-500/40 bg-amber-500/15 px-3 py-2 text-xs font-semibold text-amber-950">
            {dropDest.trim()
              ? `Chitragupt prepared your Ola ${olaCategory.replace(/_/g, " ")} ride to "${dropDest}". Waiting for your explicit Confirm in Chitragupt before opening Ola.`
              : "Chitragupt opened Ola Cab booking — please tell Chitragupt or type your destination below."}
          </div>
        )}

        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="flex flex-col gap-1">
            <label htmlFor="ola-pickup-home" className="text-xs font-bold text-ink">
              {olaRideCommand ? "Pickup Location" : `Pickup Location (${trip.origin})`}
            </label>
            <input
              id="ola-pickup-home"
              type="text"
              value={pickupHome}
              onChange={(e) => setPickupHome(e.target.value)}
              className="rounded-lg border border-white/60 bg-white/40 px-3 py-2 text-xs font-medium text-ink focus:outline-none"
            />
          </div>
          <div className="flex flex-col gap-1">
            <label htmlFor="ola-drop-dest" className="text-xs font-bold text-ink">
              Drop / Destination
            </label>
            <input
              id="ola-drop-dest"
              type="text"
              value={dropDest}
              onChange={(e) => setDropDest(e.target.value)}
              placeholder={`e.g. Charminar, ${trip.destination}`}
              className="rounded-lg border border-white/60 bg-white/40 px-3 py-2 text-xs font-medium text-ink focus:outline-none"
            />
          </div>
          <div className="flex flex-col gap-1">
            <label htmlFor="ola-category" className="text-xs font-bold text-ink">
              Cab Category
            </label>
            <select
              id="ola-category"
              value={olaCategory}
              onChange={(e) => setOlaCategory(e.target.value)}
              className="rounded-lg border border-white/60 bg-white/40 px-3 py-2 text-xs font-medium text-ink focus:outline-none"
            >
              <option value="economy_sedan">Sedan</option>
              <option value="compact">Mini</option>
              <option value="micro">Micro</option>
              <option value="luxury_sedan">Prime</option>
              <option value="economy_suv">Prime SUV</option>
              <option value="auto">Auto</option>
              <option value="bike">Bike</option>
            </select>
          </div>
          <div className="flex flex-col gap-1">
            <label htmlFor="ola-pickup-time" className="text-xs font-bold text-ink">
              Pickup Time
            </label>
            <input
              id="ola-pickup-time"
              type="time"
              value={pickupTime}
              onChange={(e) => setPickupTime(e.target.value)}
              className="rounded-lg border border-white/60 bg-white/40 px-3 py-2 text-xs font-medium text-ink focus:outline-none"
            />
          </div>
        </div>

        <div className="flex flex-wrap gap-2.5">
          {customOlaUrl && (
            <a
              href={customOlaUrl}
              target="_blank"
              rel="noopener noreferrer"
              className={`inline-flex items-center gap-1.5 rounded-lg px-4 py-2 text-xs font-bold transition-colors ${
                olaConfirmed
                  ? "bg-emerald-700 text-white hover:bg-emerald-800"
                  : "pointer-events-none bg-surface-muted text-ink-muted opacity-50"
              }`}
            >
              <Car className="h-3.5 w-3.5" />
              Book Ola ({olaWhen === "now" ? "Ride Now" : "Later"}): → {dropDest}
              <ExternalLink className="h-3 w-3" />
            </a>
          )}
          <a
            href={airportOriginUrl}
            target="_blank"
            rel="noopener noreferrer"
            className={`inline-flex items-center gap-1.5 rounded-lg px-4 py-2 text-xs font-bold transition-colors ${
              olaConfirmed
                ? "bg-accent text-white hover:bg-accent-hover"
                : "pointer-events-none bg-surface-muted text-ink-muted opacity-50"
            }`}
          >
            <Car className="h-3.5 w-3.5" />
            Book Ola: {trip.origin} Pickup → Station/Airport
            <ExternalLink className="h-3 w-3" />
          </a>

          <a
            href={airportDestUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1.5 rounded-lg border border-white/60 bg-white/30 px-4 py-2 text-xs font-bold text-ink hover:bg-white/45"
          >
            <Car className="h-3.5 w-3.5" />
            Book Ola: {trip.destination} Arrival → {hotelName}
            <ExternalLink className="h-3 w-3" />
          </a>
        </div>
      </Card>
      </div>
    </div>
  );
}
