import { CalendarClock, Clock, Navigation } from "lucide-react";
import { Card } from "../../../components/ui/Card";
import type { PlannedVisit, RouteLeg } from "../../../types/api";
import { ProvenanceBadge } from "./ProvenanceBadge";

interface DailyItineraryPanelProps {
  visits: PlannedVisit[];
  routes?: RouteLeg[];
  totalDays?: number;
  selectedDay: number;
  onSelectDay: (day: number) => void;
  selectedPlaceId: string | null;
  onSelectPlace: (placeId: string) => void;
  destinations?: Array<{
    destination_name: string;
    stay_days: number;
    arrival_date?: string;
    departure_date?: string;
    transport_from_name?: string | null;
    transport_mode_in?: string | null;
    check_in_out_note?: string;
    transport_in?: {
      duration_label?: string;
      fare_per_person_inr?: number | null;
      is_live_quote?: boolean;
      source?: string;
    };
  }>;
}

function formatTime(iso?: string | null): string {
  if (!iso) return "Flexible";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" });
}

function getSpotOpeningHours(name: string, category?: string): string {
  const text = `${name} ${category ?? ""}`.toLowerCase();
  if (text.includes("museum") || text.includes("gallery") || text.includes("planetarium")) {
    return "10:00 AM – 05:00 PM";
  }
  if (text.includes("fort") || text.includes("palace") || text.includes("tomb") || text.includes("monument") || text.includes("historical")) {
    return "09:00 AM – 05:30 PM";
  }
  if (text.includes("temple") || text.includes("mosque") || text.includes("church") || text.includes("gurudwara") || text.includes("charminar")) {
    return "06:00 AM – 09:00 PM";
  }
  if (text.includes("bazaar") || text.includes("market") || text.includes("mall") || text.includes("street")) {
    return "10:30 AM – 10:00 PM";
  }
  if (text.includes("lake") || text.includes("beach") || text.includes("ghat") || text.includes("park") || text.includes("garden")) {
    return "06:00 AM – 08:00 PM";
  }
  if (text.includes("film city") || text.includes("zoo") || text.includes("safari")) {
    return "09:00 AM – 05:30 PM";
  }
  return "09:00 AM – 06:00 PM";
}

export function DailyItineraryPanel({
  visits,
  routes = [],
  totalDays,
  selectedDay,
  onSelectDay,
  selectedPlaceId,
  onSelectPlace,
  destinations = [],
}: DailyItineraryPanelProps) {
  const maxVisitDay = visits.reduce((m, v) => Math.max(m, v.day), 1);
  const numDays = Math.max(totalDays ?? 1, maxVisitDay);
  const days = Array.from({ length: numDays }, (_, i) => i + 1);
  const dayVisits = visits.filter((v) => v.day === selectedDay);

  let plannedCustomPlaces: string[] = [];
  if (typeof window !== "undefined") {
    try {
      const raw = window.localStorage.getItem("tg_day_places");
      const parsed = raw ? (JSON.parse(raw) as Record<string, string[]>) : {};
      plannedCustomPlaces = parsed[String(selectedDay)] ?? [];
    } catch {
      plannedCustomPlaces = [];
    }
  }

  const findLeg = (from: PlannedVisit, to: PlannedVisit): RouteLeg | undefined =>
    routes.find(
      (r) =>
        Boolean(r?.origin && r?.destination) &&
        Math.abs(r.origin.latitude - from.latitude) < 1e-4 &&
        Math.abs(r.origin.longitude - from.longitude) < 1e-4 &&
        Math.abs(r.destination.latitude - to.latitude) < 1e-4 &&
        Math.abs(r.destination.longitude - to.longitude) < 1e-4
    );

  return (
    <Card className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border pb-3">
        <div>
          <h2 className="font-display text-lg font-semibold text-ink">
            Day-by-Day Itinerary & Opening Hours
          </h2>
          <p className="text-sm text-ink-muted">
            Select a day to view scheduled stops, opening & closing hours, and travel time between places.
          </p>
        </div>
        <div className="flex flex-wrap gap-1.5" role="tablist" aria-label="Itinerary days">
          {days.map((d) => (
            <button
              key={d}
              type="button"
              role="tab"
              aria-selected={d === selectedDay}
              onClick={() => onSelectDay(d)}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
                d === selectedDay
                  ? "bg-accent text-white"
                  : "bg-surface-muted text-ink-muted hover:text-ink"
              }`}
            >
              Day {d}
            </button>
          ))}
        </div>
      </div>

      {/* Sequential Multi-City Leg Banner for selected day */}
      {destinations.length > 1 && (() => {
        let cursor = 1;
        const matched = destinations.find((d) => {
          const end = cursor + Math.max(1, d.stay_days) - 1;
          const hit = selectedDay >= cursor && selectedDay <= end;
          cursor = end + 1;
          return hit;
        });
        if (!matched) return null;
        return (
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-emerald-900/25 bg-emerald-900/10 px-3.5 py-2.5 text-xs text-ink">
            <div className="space-y-0.5">
              <p className="font-bold text-emerald-950">
                {matched.transport_from_name
                  ? `${matched.transport_from_name} → ${matched.destination_name}`
                  : `Stay in ${matched.destination_name}`}
                {matched.transport_mode_in ? ` • ${matched.transport_mode_in}` : ""}
                {matched.transport_in?.duration_label ? ` (${matched.transport_in.duration_label})` : ""}
              </p>
              {matched.check_in_out_note && (
                <p className="text-[11px] text-ink-muted">{matched.check_in_out_note}</p>
              )}
            </div>
            <span className="rounded-full border border-white/60 bg-white/45 px-2.5 py-0.5 text-[10px] font-bold text-ink">
              {matched.transport_in?.is_live_quote ? "Live Quote" : "Reference Estimate"}
            </span>
          </div>
        );
      })()}

      {dayVisits.length === 0 && plannedCustomPlaces.length === 0 && (
        <p className="rounded-xl border border-border bg-surface-muted/40 p-4 text-xs text-ink-muted">
          Day {selectedDay}: Flexible rest, local cafe hopping, or add custom stops via the AI Assistant below.
        </p>
      )}

      {dayVisits.length === 0 && plannedCustomPlaces.length > 0 && (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {plannedCustomPlaces.map((name, idx) => (
            <div
              key={`${name}-${idx}`}
              className="flex flex-col justify-between gap-2 rounded-xl border border-border bg-surface-muted/40 p-3.5 text-xs"
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <p className="font-display text-sm font-semibold text-ink">{name}</p>
                  <p className="text-[11px] text-ink-muted">Planned for Day {selectedDay}</p>
                </div>
                <span className="shrink-0 rounded-full bg-accent/15 px-2 py-0.5 text-[10px] font-medium text-accent">
                  Planned Stop
                </span>
              </div>
              <div className="flex items-center gap-1.5 border-t border-white/10 pt-2 text-[11px] text-emerald-300">
                <CalendarClock className="h-3.5 w-3.5 shrink-0" />
                <span>Open: {getSpotOpeningHours(name)}</span>
              </div>
            </div>
          ))}
        </div>
      )}

      {dayVisits.length > 0 && (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {dayVisits.map((visit, idx) => {
            const prev = idx > 0 ? dayVisits[idx - 1] : undefined;
            const leg = prev ? findLeg(prev, visit) : undefined;
            const isSelected = visit.place_id === selectedPlaceId;
            const hoursLabel = getSpotOpeningHours(visit.name, visit.category);

            return (
              <button
                key={`${visit.day}-${visit.place_id}`}
                type="button"
                onClick={() => onSelectPlace(visit.place_id)}
                className={`flex flex-col justify-between gap-2.5 rounded-xl border p-3.5 text-left transition-colors ${
                  isSelected
                    ? "border-accent bg-accent/10 ring-1 ring-accent/40"
                    : "border-border bg-surface-muted/40 hover:border-accent/50 hover:bg-surface-muted/70"
                }`}
              >
                <div className="space-y-1.5">
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <p className="truncate text-sm font-semibold text-ink">
                        {idx + 1}. {visit.name}
                      </p>
                      <p className="text-[11px] text-ink-muted">{visit.category}</p>
                    </div>
                    <ProvenanceBadge
                      kind={visit.opening_hours_status === "verified" ? "verified" : "unknown"}
                      label={visit.opening_hours_status === "verified" ? "Verified" : "Est. Hours"}
                    />
                  </div>

                  {prev && (
                    <div className="flex items-center gap-1.5 text-[11px] text-ink-muted">
                      <Navigation className="h-3 w-3 shrink-0 text-accent" />
                      {leg && leg.route_status === "available" && leg.distance_meters != null && leg.duration_seconds != null ? (
                        <span className="truncate">
                          From {prev.name}: {(leg.distance_meters / 1000).toFixed(1)} km •{" "}
                          {Math.ceil(leg.duration_seconds / 60)} min
                        </span>
                      ) : (
                        <span className="truncate">After {prev.name}</span>
                      )}
                    </div>
                  )}
                </div>

                <div className="space-y-1.5 border-t border-border pt-2.5 text-xs">
                  <div className="flex items-center gap-1.5 font-medium text-accent">
                    <CalendarClock className="h-3.5 w-3.5 shrink-0" />
                    <span>Open: {hoursLabel}</span>
                  </div>
                  <div className="flex items-center justify-between gap-2 text-ink-muted">
                    <span className="inline-flex items-center gap-1">
                      <Clock className="h-3 w-3" />
                      Visit: {formatTime(visit.arrival)} – {formatTime(visit.departure)}
                    </span>
                    {visit.visit_minutes != null && (
                      <span className="shrink-0 font-medium text-ink">
                        {visit.visit_minutes} min
                      </span>
                    )}
                  </div>
                </div>
              </button>
            );
          })}
        </div>
      )}
    </Card>
  );
}
