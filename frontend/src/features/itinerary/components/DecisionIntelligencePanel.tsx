import { Compass, ExternalLink, MapPin, Navigation, Route } from "lucide-react";
import { useMemo, useState } from "react";
import { Card } from "../../../components/ui/Card";
import type { ItineraryProposal } from "../../../types/api";
import { ProvenanceBadge } from "./ProvenanceBadge";

export interface RankedOptionItem {
  candidate: Record<string, unknown>;
  explanation: string;
  comparable_nightly_paise?: number;
  total_fare_paise?: number;
}

interface DecisionIntelligencePanelProps {
  proposal?: ItineraryProposal | null;
  restaurants?: RankedOptionItem[];
  destination?: string;
  origin?: string;
  onSelectPlace?: (placeId: string) => void;
}

function haversineKm(lat1: number, lon1: number, lat2: number, lon2: number): number {
  const toRad = (v: number) => (v * Math.PI) / 180;
  const R = 6371;
  const dLat = toRad(lat2 - lat1);
  const dLon = toRad(lon2 - lon1);
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLon / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(Math.min(1, a)));
}

export function DecisionIntelligencePanel({
  proposal,
  restaurants = [],
  destination = "Destination",
  origin = "Origin",
  onSelectPlace,
}: DecisionIntelligencePanelProps) {
  const [dayFilter, setDayFilter] = useState<number | "all">("all");
  const [travelMode, setTravelMode] = useState<"driving" | "walking" | "transit">("driving");
  const routes = proposal?.routes ?? [];
  const visits = proposal?.visits ?? [];

  const locationOptions = useMemo(() => {
    const items: Array<{ id: string; label: string; lat?: number; lon?: number }> = [];
    if (proposal?.hotel?.name) {
      items.push({
        id: "hotel",
        label: `Hotel: ${proposal.hotel.name}`,
        lat: proposal.hotel.latitude,
        lon: proposal.hotel.longitude,
      });
    }
    const seen = new Set<string>();
    for (const v of visits) {
      if (seen.has(v.name)) continue;
      seen.add(v.name);
      items.push({
        id: v.place_id,
        label: `${v.name} (Day ${v.day})`,
        lat: v.latitude,
        lon: v.longitude,
      });
    }
    for (const r of restaurants.slice(0, 4)) {
      const name = String(r.candidate?.name ?? "");
      if (name && !seen.has(name)) {
        seen.add(name);
        items.push({ id: `rest-${name}`, label: `${name}, ${destination}` });
      }
    }
    if (items.length === 0) {
      items.push({ id: "orig", label: origin }, { id: "dest", label: destination });
    }
    return items;
  }, [proposal?.hotel, visits, restaurants, destination, origin]);

  const [fromLoc, setFromLoc] = useState<string>(locationOptions[0]?.label ?? origin);
  const [toLoc, setToLoc] = useState<string>(
    locationOptions[1]?.label ?? locationOptions[0]?.label ?? destination
  );

  const labelForPoint = (lat: number, lon: number): { name: string; placeId?: string; day?: number } => {
    const match = visits.find(
      (v) => Math.abs(v.latitude - lat) < 1e-3 && Math.abs(v.longitude - lon) < 1e-3
    );
    if (match) return { name: match.name, placeId: match.place_id, day: match.day };
    return { name: `${lat.toFixed(2)}, ${lon.toFixed(2)}` };
  };

  const meaningfulLegs = useMemo(() => {
    const base = routes.filter(
      (r) => r.route_status === "available" && (r.distance_meters ?? 0) > 50
    );
    if (dayFilter === "all") return base;
    return base.filter((leg) => {
      const o = labelForPoint(leg.origin.latitude, leg.origin.longitude);
      const d = labelForPoint(leg.destination.latitude, leg.destination.longitude);
      return o.day === dayFilter || d.day === dayFilter;
    });
  }, [routes, dayFilter, visits]);

  const fromObj = locationOptions.find((l) => l.label === fromLoc);
  const toObj = locationOptions.find((l) => l.label === toLoc);

  const calculatedDistance = useMemo(() => {
    if (
      fromObj?.lat != null &&
      fromObj?.lon != null &&
      toObj?.lat != null &&
      toObj?.lon != null
    ) {
      const matrixMatch = routes.find(
        (r) =>
          Math.abs(r.origin.latitude - fromObj.lat!) < 1e-3 &&
          Math.abs(r.origin.longitude - fromObj.lon!) < 1e-3 &&
          Math.abs(r.destination.latitude - toObj.lat!) < 1e-3 &&
          Math.abs(r.destination.longitude - toObj.lon!) < 1e-3 &&
          r.distance_meters != null
      );
      if (matrixMatch && matrixMatch.distance_meters != null && matrixMatch.duration_seconds != null) {
        return {
          km: (matrixMatch.distance_meters / 1000).toFixed(1),
          mins: Math.ceil(matrixMatch.duration_seconds / 60),
          source: "Measured Route",
        };
      }
      const straightKm = haversineKm(fromObj.lat, fromObj.lon, toObj.lat, toObj.lon);
      const roadKm = straightKm * 1.25;
      const speedKmh = travelMode === "walking" ? 4.5 : travelMode === "transit" ? 22 : 30;
      const mins = Math.max(2, Math.round((roadKm / speedKmh) * 60));
      return {
        km: roadKm.toFixed(1),
        mins,
        source: "Map Estimate",
      };
    }
    return null;
  }, [fromObj, toObj, routes, travelMode]);

  const mapsDirectionsUrl = useMemo(() => {
    const orig =
      fromObj?.lat != null && fromObj?.lon != null
        ? `${fromObj.lat},${fromObj.lon}`
        : `${fromLoc}, ${destination}`;
    const dest =
      toObj?.lat != null && toObj?.lon != null
        ? `${toObj.lat},${toObj.lon}`
        : `${toLoc}, ${destination}`;
    const params = new URLSearchParams({
      api: "1",
      origin: orig,
      destination: dest,
      travelmode: travelMode,
    });
    return `https://www.google.com/maps/dir/?${params.toString()}`;
  }, [fromObj, toObj, fromLoc, toLoc, destination, travelMode]);

  const uniqueDays = useMemo(
    () => Array.from(new Set(visits.map((v) => v.day))).sort((a, b) => a - b),
    [visits]
  );

  return (
    <Card className="space-y-6 p-6">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border pb-4">
        <div>
          <h2 className="flex items-center gap-2 font-display text-lg font-semibold text-ink">
            <Compass className="h-5 w-5 text-accent" />
            Smart Trip Insights & Route Planner
          </h2>
          <p className="mt-1 text-sm text-ink-muted">
            Check distance between any two stops via Google Maps and explore your day-by-day route transitions.
          </p>
        </div>
        <ProvenanceBadge kind="verified" label="Time-Optimized Routes" />
      </div>

      {/* Interactive Distance Checker via Google Maps */}
      <div className="space-y-3 rounded-2xl border border-accent/30 bg-accent/10 p-4 text-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="flex items-center gap-2 font-semibold text-ink">
            <MapPin className="h-4 w-4 text-accent" />
            Check Distance Between Two Locations (via Maps)
          </span>
          {calculatedDistance && (
            <span className="rounded-full bg-emerald-500/20 px-3 py-1 text-xs font-semibold text-emerald-400">
              {calculatedDistance.km} km • ~{calculatedDistance.mins} min ({calculatedDistance.source})
            </span>
          )}
        </div>

        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <select
            value={fromLoc}
            onChange={(e) => setFromLoc(e.target.value)}
            aria-label="Origin location for distance check"
            className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-ink"
          >
            {locationOptions.map((loc) => (
              <option key={`from-${loc.id}`} value={loc.label}>
                From: {loc.label}
              </option>
            ))}
          </select>

          <select
            value={toLoc}
            onChange={(e) => setToLoc(e.target.value)}
            aria-label="Destination location for distance check"
            className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-ink"
          >
            {locationOptions.map((loc) => (
              <option key={`to-${loc.id}`} value={loc.label}>
                To: {loc.label}
              </option>
            ))}
          </select>

          <select
            value={travelMode}
            onChange={(e) => setTravelMode(e.target.value as "driving" | "walking" | "transit")}
            aria-label="Travel mode for distance check"
            className="rounded-lg border border-border bg-surface px-3 py-2.5 text-sm text-ink"
          >
            <option value="driving">Mode: Drive / Cab</option>
            <option value="walking">Mode: Walk</option>
            <option value="transit">Mode: Public Transit</option>
          </select>

          <a
            href={mapsDirectionsUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-accent px-4 py-2.5 text-sm font-semibold text-white transition-opacity hover:opacity-90"
          >
            <Navigation className="h-4 w-4" />
            Open in Google Maps
            <ExternalLink className="h-3.5 w-3.5" />
          </a>
        </div>
      </div>

      {/* Dynamic Stop-to-Stop Route Legs with Day Filter */}
      <div className="space-y-3 text-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="flex items-center gap-2 font-semibold text-ink">
            <Route className="h-4 w-4 text-accent" />
            Stop-to-Stop Route Transitions ({meaningfulLegs.length} legs)
          </span>
          <div className="flex flex-wrap items-center gap-1.5">
            <button
              type="button"
              onClick={() => setDayFilter("all")}
              className={`rounded-lg px-3 py-1 text-xs font-semibold ${
                dayFilter === "all"
                  ? "bg-accent text-white"
                  : "bg-surface-muted text-ink-muted hover:text-ink"
              }`}
            >
              All Days
            </button>
            {uniqueDays.map((d) => (
              <button
                key={d}
                type="button"
                onClick={() => setDayFilter(d)}
                className={`rounded-lg px-3 py-1 text-xs font-semibold ${
                  dayFilter === d
                    ? "bg-accent text-white"
                    : "bg-surface-muted text-ink-muted hover:text-ink"
                }`}
              >
                Day {d}
              </button>
            ))}
          </div>
        </div>

        {meaningfulLegs.length === 0 ? (
          <p className="text-ink-muted">Stops are clustered within walking/short-hop distance.</p>
        ) : (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {meaningfulLegs.slice(0, 12).map((leg, i) => {
              const orig = labelForPoint(leg.origin.latitude, leg.origin.longitude);
              const dest = labelForPoint(leg.destination.latitude, leg.destination.longitude);
              const legMapUrl = `https://www.google.com/maps/dir/?api=1&origin=${leg.origin.latitude},${leg.origin.longitude}&destination=${leg.destination.latitude},${leg.destination.longitude}&travelmode=driving`;
              return (
                <div
                  key={i}
                  onClick={() => dest.placeId && onSelectPlace?.(dest.placeId)}
                  className="flex cursor-pointer items-center justify-between gap-2 rounded-xl border border-border bg-surface-muted/50 p-3.5 transition-colors hover:border-accent/60"
                >
                  <div className="min-w-0">
                    <p className="truncate font-semibold text-ink">
                      {orig.name} → {dest.name}
                    </p>
                    <p className="mt-0.5 text-xs text-ink-muted">
                      {((leg.distance_meters ?? 0) / 1000).toFixed(1)} km •{" "}
                      {Math.ceil((leg.duration_seconds ?? 0) / 60)} min
                    </p>
                  </div>
                  <a
                    href={legMapUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    onClick={(e) => e.stopPropagation()}
                    className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-border bg-surface px-2.5 py-1.5 text-xs font-medium text-ink hover:border-accent hover:text-accent"
                  >
                    Maps
                    <ExternalLink className="h-3 w-3" />
                  </a>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </Card>
  );
}
