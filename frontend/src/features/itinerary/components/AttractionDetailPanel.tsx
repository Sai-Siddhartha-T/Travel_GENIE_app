import { Clock, MapPin } from "lucide-react";
import { useMemo } from "react";
import { Card } from "../../../components/ui/Card";
import type { PlannedVisit } from "../../../types/api";
import { CITIES, getCityFamousPlaces } from "../../destinations/data/cities";
import { ProvenanceBadge } from "./ProvenanceBadge";

function findLandmarkImage(placeName: string): string | null {
  const norm = placeName.trim().toLowerCase();
  for (const city of CITIES) {
    const places = getCityFamousPlaces(city);
    const match = places.find(
      (p) =>
        p.name.toLowerCase() === norm ||
        norm.includes(p.name.toLowerCase()) ||
        p.name.toLowerCase().includes(norm)
    );
    if (match) return match.image;
  }
  return null;
}

export function AttractionDetailPanel({
  visit,
  fallbackDayPlace,
}: {
  visit?: PlannedVisit;
  fallbackDayPlace?: { day: number; name: string; destination?: string } | null;
}) {
  const activeName = visit?.name ?? fallbackDayPlace?.name ?? "";
  const photoUrl = useMemo(() => (activeName ? findLandmarkImage(activeName) : null), [activeName]);

  if (!visit && !fallbackDayPlace) {
    return (
      <Card>
        <p className="text-sm text-ink-muted">
          Select an attraction or day from the itinerary above to inspect its details.
        </p>
      </Card>
    );
  }

  const displayDay = visit?.day ?? fallbackDayPlace?.day ?? 1;
  const displayCategory = visit?.category ?? "Selected Day Stop";

  return (
    <Card className="space-y-4">
      {photoUrl && (
        <div className="relative h-44 w-full overflow-hidden rounded-xl border border-border bg-stone-900">
          <img
            src={photoUrl}
            alt={activeName}
            className="h-full w-full object-cover"
          />
          <div className="absolute inset-0 bg-gradient-to-t from-stone-950/85 via-transparent to-transparent" />
          <span className="absolute bottom-2.5 left-3 rounded-full bg-stone-950/75 px-2.5 py-0.5 text-[11px] font-semibold text-white backdrop-blur-sm">
            Day {displayDay} Stop
          </span>
        </div>
      )}

      <div>
        <h3 className="font-display text-xl font-semibold text-ink">{activeName}</h3>
        <p className="text-sm text-ink-muted">{displayCategory}</p>
      </div>

      <div className="flex flex-wrap gap-1.5">
        <ProvenanceBadge
          kind={visit?.opening_hours_status === "verified" ? "verified" : "estimated"}
          label={
            visit?.opening_hours_status === "verified"
              ? "Opening hours verified"
              : "Confirm local opening hours"
          }
        />
      </div>

      <dl className="grid grid-cols-2 gap-3 border-t border-border pt-3 text-sm">
        <div>
          <dt className="text-ink-muted">Coordinates</dt>
          <dd className="mt-0.5 inline-flex items-center gap-1 font-medium text-ink">
            <MapPin className="h-3 w-3 text-accent" />
            {visit
              ? `${visit.latitude.toFixed(4)}, ${visit.longitude.toFixed(4)}`
              : fallbackDayPlace?.destination ?? "City center"}
          </dd>
        </div>
        <div>
          <dt className="text-ink-muted">Visit Duration</dt>
          <dd className="mt-0.5 inline-flex items-center gap-1 font-medium text-ink">
            <Clock className="h-3 w-3 text-accent" />
            {visit?.visit_minutes != null ? `${visit.visit_minutes} min` : "90 min"}
          </dd>
        </div>
        <div>
          <dt className="text-ink-muted">Entry Fee</dt>
          <dd className="mt-0.5 font-medium text-ink">
            {visit?.estimated_cost != null ? `₹${visit.estimated_cost}` : "Included / Check at gate"}
          </dd>
        </div>
        <div>
          <dt className="text-ink-muted">Scheduled Day</dt>
          <dd className="mt-0.5 font-medium text-ink">Day {displayDay}</dd>
        </div>
      </dl>
    </Card>
  );
}
