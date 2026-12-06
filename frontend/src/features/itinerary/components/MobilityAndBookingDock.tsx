import { useMutation, useQuery } from "@tanstack/react-query";
import { Car, ExternalLink, Hotel, Plane, Search, Star, Train, Utensils } from "lucide-react";
import { useState } from "react";
import { type IndiaFlightItem, searchIndiaFlights } from "../../../api/trips";
import { Button } from "../../../components/ui/Button";
import { Card } from "../../../components/ui/Card";
import type { ItineraryProposal, TripResponse } from "../../../types/api";
import type { RankedOptionItem } from "./DecisionIntelligencePanel";

/** Builds an Ola Web Deep Link following d:\Travel-Genie\ola_deep_link.txt parameters. */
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
    <div className="flex flex-col justify-between gap-2 rounded-xl border border-border bg-surface-muted/40 p-3 text-xs">
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="font-semibold text-ink">
            {flight.carrier} • {flight.flight_number}
          </p>
          <p className="mt-0.5 text-[11px] text-ink-muted">
            {flight.departure_airport} ({formatFlightTime(flight.departure_time)}) →{" "}
            {flight.arrival_airport} ({formatFlightTime(flight.arrival_time)})
          </p>
        </div>
        <span className="shrink-0 rounded-md bg-emerald-500/15 px-2 py-0.5 font-semibold text-emerald-400">
          {fare}
        </span>
      </div>
      <div className="flex items-center justify-between text-[11px] text-ink-muted">
        <span>
          {flight.duration_minutes} min • {flight.stops === 0 ? "Non-stop" : `${flight.stops} stop(s)`}
        </span>
        <span className="uppercase text-[10px] text-ink-muted">{flight.source}</span>
      </div>
    </div>
  );
}

export function MobilityAndBookingDock({
  trip,
  proposal,
  transportOptions = [],
  hotels = [],
  restaurants = [],
  isFetchingTransport = false,
  isFetchingHotels = false,
  isFetchingRestaurants = false,
  onRefreshTransport,
  onRefreshHotels,
  onRefreshRestaurants,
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
  const [pickupHome, setPickupHome] = useState(`Home, ${trip.origin}`);
  const [pickupTime, setPickupTime] = useState("06:30");
  const [olaConfirmed, setOlaConfirmed] = useState(true);
  const [flightDir, setFlightDir] = useState<"outbound" | "return" | "custom">("outbound");
  const [customOrigin, setCustomOrigin] = useState("Delhi");
  const [customDest, setCustomDest] = useState("Goa");
  const [customDate, setCustomDate] = useState(trip.departure_date);

  const outboundFlightsQuery = useQuery({
    queryKey: ["india-flights-outbound", trip.trip_id, trip.origin, trip.destination, trip.departure_date],
    queryFn: () =>
      searchIndiaFlights(trip.origin, trip.destination, trip.departure_date, trip.travellers),
    staleTime: 5 * 60 * 1000,
  });

  const returnFlightsQuery = useQuery({
    queryKey: ["india-flights-return", trip.trip_id, trip.destination, trip.origin, trip.return_date],
    queryFn: () =>
      searchIndiaFlights(trip.destination, trip.origin, trip.return_date, trip.travellers),
    staleTime: 5 * 60 * 1000,
  });

  const customFlightsMutation = useMutation({
    mutationFn: () =>
      searchIndiaFlights(customOrigin.trim(), customDest.trim(), customDate, trip.travellers),
  });

  const trainOptions = transportOptions.filter(
    (o) => String(o.candidate?.mode) === "train"
  );

  const hotelName =
    (proposal as { hotel_origin?: { name?: string } } | null | undefined)?.hotel_origin?.name ??
    `Hotel in ${trip.destination}`;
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

  const outboundFlights = outboundFlightsQuery.data?.flights ?? [];
  const returnFlights = returnFlightsQuery.data?.flights ?? [];
  const customFlights = customFlightsMutation.data?.flights ?? [];

  return (
    <Card className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="font-display text-base font-semibold text-ink">
            Travel Mobility, Flights (SerpApi), Railways (IRCTC), Hotels & Ola Cabs
          </h2>
          <p className="text-xs text-ink-muted">
            Live {trip.origin} ↔ {trip.destination} flights, custom India flight search, hotels with photos, IRCTC & Ola Cabs.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button
            variant="secondary"
            size="sm"
            onClick={() => {
              onRefreshTransport?.();
              void outboundFlightsQuery.refetch();
              void returnFlightsQuery.refetch();
            }}
            disabled={isFetchingTransport || outboundFlightsQuery.isFetching}
          >
            <Plane className="h-3.5 w-3.5" />
            {isFetchingTransport || outboundFlightsQuery.isFetching
              ? "Loading..."
              : "Refresh Flights & Trains"}
          </Button>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => onRefreshHotels?.()}
            disabled={isFetchingHotels}
          >
            <Hotel className="h-3.5 w-3.5" />
            {isFetchingHotels ? "Loading..." : "Refresh Hotels"}
          </Button>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => onRefreshRestaurants?.()}
            disabled={isFetchingRestaurants}
          >
            <Utensils className="h-3.5 w-3.5" />
            {isFetchingRestaurants ? "Loading..." : "Refresh Cafes & Food"}
          </Button>
        </div>
      </div>

      {/* SerpApi Flights: Outbound, Return & Custom India Search */}
      <div className="space-y-3 rounded-xl border border-border bg-surface-muted/20 p-3.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-ink-muted">
            <Plane className="h-3.5 w-3.5 text-accent" />
            Live Flights (SerpApi Google Flights)
          </h3>
          <div className="flex flex-wrap gap-1.5">
            <button
              type="button"
              onClick={() => setFlightDir("outbound")}
              className={`rounded-md px-2.5 py-1 text-xs font-medium ${
                flightDir === "outbound"
                  ? "bg-accent text-white"
                  : "bg-surface-muted text-ink-muted hover:text-ink"
              }`}
            >
              {trip.origin} → {trip.destination} ({outboundFlights.length})
            </button>
            <button
              type="button"
              onClick={() => setFlightDir("return")}
              className={`rounded-md px-2.5 py-1 text-xs font-medium ${
                flightDir === "return"
                  ? "bg-accent text-white"
                  : "bg-surface-muted text-ink-muted hover:text-ink"
              }`}
            >
              {trip.destination} → {trip.origin} ({returnFlights.length})
            </button>
            <button
              type="button"
              onClick={() => setFlightDir("custom")}
              className={`rounded-md px-2.5 py-1 text-xs font-medium ${
                flightDir === "custom"
                  ? "bg-accent text-white"
                  : "bg-surface-muted text-ink-muted hover:text-ink"
              }`}
            >
              Search India Flights
            </button>
          </div>
        </div>

        {flightDir === "outbound" && (
          outboundFlightsQuery.isLoading ? (
            <p className="text-xs text-ink-muted">Searching {trip.origin} → {trip.destination} flights...</p>
          ) : outboundFlights.length > 0 ? (
            <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
              {outboundFlights.slice(0, 6).map((f) => (
                <FlightCard key={f.candidate_id} flight={f} />
              ))}
            </div>
          ) : (
            <p className="text-xs text-ink-muted">
              No outbound flights returned for {trip.origin} → {trip.destination} on {trip.departure_date}.
            </p>
          )
        )}

        {flightDir === "return" && (
          returnFlightsQuery.isLoading ? (
            <p className="text-xs text-ink-muted">Searching {trip.destination} → {trip.origin} return flights...</p>
          ) : returnFlights.length > 0 ? (
            <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
              {returnFlights.slice(0, 6).map((f) => (
                <FlightCard key={f.candidate_id} flight={f} />
              ))}
            </div>
          ) : (
            <p className="text-xs text-ink-muted">
              No return flights returned for {trip.destination} → {trip.origin} on {trip.return_date}.
            </p>
          )
        )}

        {flightDir === "custom" && (
          <div className="space-y-3">
            <div className="grid gap-2 sm:grid-cols-4">
              <input
                type="text"
                value={customOrigin}
                onChange={(e) => setCustomOrigin(e.target.value)}
                placeholder="From (e.g. Delhi, Mumbai)"
                aria-label="Flight origin city"
                className="rounded-lg border border-border bg-surface px-3 py-1.5 text-xs text-ink"
              />
              <input
                type="text"
                value={customDest}
                onChange={(e) => setCustomDest(e.target.value)}
                placeholder="To (e.g. Goa, Bengaluru)"
                aria-label="Flight destination city"
                className="rounded-lg border border-border bg-surface px-3 py-1.5 text-xs text-ink"
              />
              <input
                type="date"
                value={customDate}
                onChange={(e) => setCustomDate(e.target.value)}
                aria-label="Flight travel date"
                className="rounded-lg border border-border bg-surface px-3 py-1.5 text-xs text-ink"
              />
              <Button
                variant="primary"
                size="sm"
                onClick={() => customFlightsMutation.mutate()}
                disabled={customFlightsMutation.isPending || !customOrigin.trim() || !customDest.trim()}
              >
                <Search className="h-3.5 w-3.5" />
                {customFlightsMutation.isPending ? "Searching..." : "Search Flights"}
              </Button>
            </div>
            {customFlights.length > 0 ? (
              <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
                {customFlights.slice(0, 6).map((f) => (
                  <FlightCard key={f.candidate_id} flight={f} />
                ))}
              </div>
            ) : customFlightsMutation.isSuccess ? (
              <p className="text-xs text-ink-muted">
                No flights found for {customOrigin} → {customDest} on {customDate}.
              </p>
            ) : (
              <p className="text-xs text-ink-muted">
                Enter any two Indian cities (e.g., Delhi → Goa, Mumbai → Bengaluru) and click Search Flights.
              </p>
            )}
          </div>
        )}
      </div>

      {/* Railway Cards -> Clicking opens IRCTC */}
      <div className="space-y-2">
        <h3 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-ink-muted">
          <Train className="h-3.5 w-3.5 text-accent" />
          Railways (Click card to open IRCTC)
        </h3>
        <div className="grid gap-2.5 sm:grid-cols-2">
          {(trainOptions.length > 0
            ? trainOptions.slice(0, 2)
            : [
                {
                  explanation: `${trip.origin} → ${trip.destination} Express • Check live trains & seat availability`,
                  candidate: { name: `${trip.origin}–${trip.destination} Superfast Express` },
                },
              ]
          ).map((opt, idx) => (
            <a
              key={idx}
              href="https://www.irctc.co.in/nget/train-search"
              target="_blank"
              rel="noopener noreferrer"
              className="flex items-center justify-between rounded-xl border border-border bg-surface-muted/40 p-3 text-left transition-colors hover:border-accent hover:bg-accent/5"
            >
              <div>
                <p className="text-xs font-semibold text-ink">
                  {String(opt.candidate?.name ?? `${trip.origin} → ${trip.destination} Train`)}
                </p>
                <p className="mt-0.5 text-[11px] text-ink-muted">{opt.explanation}</p>
              </div>
              <ExternalLink className="h-4 w-4 shrink-0 text-accent" />
            </a>
          ))}
        </div>
      </div>

      {/* Hotels with Images */}
      <div className="space-y-2">
        <h3 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-ink-muted">
          <Hotel className="h-3.5 w-3.5 text-accent" />
          Recommended Hotels in {trip.destination}
        </h3>
        {isFetchingHotels && hotels.length === 0 ? (
          <p className="text-xs text-ink-muted">Loading hotels from SerpApi...</p>
        ) : hotels.length > 0 ? (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {hotels.slice(0, 6).map((h, i) => {
              const cand = h.candidate as {
                name?: string;
                rating?: number;
                address?: string;
                image_url?: string | null;
              };
              return (
                <div
                  key={i}
                  className="overflow-hidden rounded-xl border border-border bg-surface-muted/40 text-xs"
                >
                  {cand.image_url ? (
                    <img
                      src={cand.image_url}
                      alt={cand.name ?? `Hotel #${i + 1}`}
                      loading="lazy"
                      className="h-32 w-full object-cover"
                    />
                  ) : (
                    <div className="flex h-24 w-full items-center justify-center bg-gradient-to-br from-emerald-950/60 to-stone-900 text-ink-muted">
                      <Hotel className="h-6 w-6 opacity-50" />
                    </div>
                  )}
                  <div className="p-3">
                    <div className="flex items-start justify-between gap-2">
                      <p className="font-semibold text-ink">{cand.name ?? `Hotel #${i + 1}`}</p>
                      {cand.rating != null && (
                        <span className="inline-flex shrink-0 items-center gap-0.5 text-[11px] font-medium text-amber-400">
                          <Star className="h-3 w-3 fill-amber-400" />
                          {cand.rating}
                        </span>
                      )}
                    </div>
                    {h.comparable_nightly_paise != null && (
                      <p className="mt-1 text-xs font-semibold text-emerald-400">
                        ₹{Math.round(h.comparable_nightly_paise / 100).toLocaleString("en-IN")} / night
                      </p>
                    )}
                    <p className="mt-1 text-[11px] text-ink-muted">{h.explanation}</p>
                  </div>
                </div>
              );
            })}
          </div>
        ) : (
          <p className="text-xs text-ink-muted">No hotels returned yet. Click Refresh Hotels to retry.</p>
        )}
      </div>

      {/* Cafes & Restaurants */}
      <div className="space-y-2">
        <h3 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-ink-muted">
          <Utensils className="h-3.5 w-3.5 text-accent" />
          Cafes & Restaurants in {trip.destination}
        </h3>
        {isFetchingRestaurants && restaurants.length === 0 ? (
          <p className="text-xs text-ink-muted">Loading cafes & restaurants from SerpApi...</p>
        ) : restaurants.length > 0 ? (
          <div className="grid gap-2.5 sm:grid-cols-3">
            {restaurants.slice(0, 6).map((r, i) => {
              const cand = r.candidate as { name?: string; rating?: number; cuisine?: string };
              return (
                <div key={i} className="rounded-xl border border-border bg-surface-muted/40 p-3 text-xs">
                  <div className="flex items-start justify-between gap-2">
                    <p className="font-semibold text-ink">{cand.name ?? `Restaurant #${i + 1}`}</p>
                    {cand.rating != null && (
                      <span className="inline-flex shrink-0 items-center gap-0.5 text-[11px] font-medium text-amber-400">
                        <Star className="h-3 w-3 fill-amber-400" />
                        {cand.rating}
                      </span>
                    )}
                  </div>
                  {cand.cuisine && <p className="mt-0.5 text-[11px] text-emerald-400">{cand.cuisine}</p>}
                  <p className="mt-1 text-[11px] text-ink-muted">{r.explanation}</p>
                </div>
              );
            })}
          </div>
        ) : (
          <p className="text-xs text-ink-muted">No restaurants returned yet. Click Refresh Cafes & Food to retry.</p>
        )}
      </div>

      {/* Ola Cab Transfers with Direct Ola Booking Link Buttons */}
      <div className="space-y-3 rounded-xl border border-emerald-500/25 bg-emerald-950/20 p-3.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-ink">
            <Car className="h-3.5 w-3.5 text-emerald-400" />
            Ola Cab Transfers (Home → Airport/Station & Airport → Hotel)
          </h3>
          <label className="inline-flex items-center gap-1.5 text-xs font-medium text-ink">
            <input
              type="checkbox"
              checked={olaConfirmed}
              onChange={(e) => setOlaConfirmed(e.target.checked)}
              className="rounded border-border"
            />
            Pickup details ready
          </label>
        </div>

        <div className="grid gap-2 sm:grid-cols-2">
          <input
            type="text"
            value={pickupHome}
            onChange={(e) => setPickupHome(e.target.value)}
            aria-label="Home pickup address"
            className="rounded-lg border border-border bg-surface px-3 py-1.5 text-xs text-ink"
          />
          <input
            type="time"
            value={pickupTime}
            onChange={(e) => setPickupTime(e.target.value)}
            aria-label="Cab pickup time"
            className="rounded-lg border border-border bg-surface px-3 py-1.5 text-xs text-ink"
          />
        </div>

        <div className="flex flex-wrap gap-2.5">
          <a
            href={airportOriginUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500 px-3.5 py-2 text-xs font-semibold text-stone-950 shadow-sm transition-colors hover:bg-emerald-400"
          >
            <Car className="h-3.5 w-3.5" />
            Book Ola Cab: Home → {trip.origin} Airport/Station
            <ExternalLink className="h-3.5 w-3.5" />
          </a>
          <a
            href={airportDestUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500 px-3.5 py-2 text-xs font-semibold text-stone-950 shadow-sm transition-colors hover:bg-emerald-400"
          >
            <Car className="h-3.5 w-3.5" />
            Book Ola Cab: {trip.destination} Airport → {hotelName}
            <ExternalLink className="h-3.5 w-3.5" />
          </a>
        </div>
      </div>
    </Card>
  );
}
