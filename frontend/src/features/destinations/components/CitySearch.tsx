import { ArrowLeftRight, Search } from "lucide-react";
import { Button } from "../../../components/ui/Button";
import { CITIES, TRAVEL_CATEGORIES } from "../data/cities";
import type { TravelCategory } from "../types";

interface CitySearchProps {
  originId: string;
  destinationId: string | null;
  onSelectOrigin: (id: string) => void;
  onSelectDestination: (id: string | null) => void;
  onSwap: () => void;
  searchQuery: string;
  onSearchChange: (q: string) => void;
  selectedCategory: TravelCategory | null;
  onCategoryChange: (cat: TravelCategory | null) => void;
  onPlanTrip: () => void;
}

export function CitySearch({
  originId,
  destinationId,
  onSelectOrigin,
  onSelectDestination,
  onSwap,
  searchQuery,
  onSearchChange,
  selectedCategory,
  onCategoryChange,
  onPlanTrip,
}: CitySearchProps) {
  return (
    <div className="space-y-4 rounded-2xl border border-border bg-surface p-5 shadow-card">
      <div className="grid gap-3 md:grid-cols-[1fr_auto_1fr_auto] md:items-end">
        <div className="flex flex-col gap-1.5">
          <label htmlFor="origin-select" className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
            Origin City
          </label>
          <select
            id="origin-select"
            value={originId}
            onChange={(e) => onSelectOrigin(e.target.value)}
            className="w-full rounded-lg border border-border bg-surface px-3 py-2.5 text-sm font-medium text-ink focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
          >
            {CITIES.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}, {c.state}
              </option>
            ))}
          </select>
        </div>

        <Button
          variant="secondary"
          size="md"
          onClick={onSwap}
          disabled={!destinationId}
          aria-label="Swap origin and destination"
          className="md:mb-0.5"
        >
          <ArrowLeftRight className="h-4 w-4" />
        </Button>

        <div className="flex flex-col gap-1.5">
          <label htmlFor="destination-select" className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
            Destination City
          </label>
          <select
            id="destination-select"
            value={destinationId ?? ""}
            onChange={(e) => onSelectDestination(e.target.value || null)}
            className="w-full rounded-lg border border-border bg-surface px-3 py-2.5 text-sm font-medium text-ink focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
          >
            <option value="">Select a destination...</option>
            {CITIES.filter((c) => c.id !== originId).map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}, {c.state}
              </option>
            ))}
          </select>
        </div>

        <Button
          variant="primary"
          size="lg"
          onClick={onPlanTrip}
          disabled={!destinationId}
          className="w-full md:w-auto"
        >
          Plan My Trip
        </Button>
      </div>

      <div className="flex flex-col gap-3 border-t border-border pt-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="relative flex-1 max-w-sm">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-muted" />
          <input
            type="search"
            value={searchQuery}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="Search all 20 Indian cities, states, landmarks..."
            aria-label="Search all 20 Indian cities"
            className="w-full rounded-lg border border-border bg-canvas py-2 pl-9 pr-3 text-sm text-ink placeholder:text-ink-muted focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
          />
        </div>

        <div className="flex flex-wrap gap-1.5" role="group" aria-label="Travel categories">
          <button
            type="button"
            onClick={() => onCategoryChange(null)}
            className={`rounded-full px-3 py-1 text-xs font-medium transition-colors ${
              selectedCategory === null
                ? "bg-accent text-white"
                : "bg-surface-muted text-ink-muted hover:text-ink"
            }`}
          >
            All
          </button>
          {TRAVEL_CATEGORIES.map((cat) => (
            <button
              key={cat}
              type="button"
              onClick={() => onCategoryChange(selectedCategory === cat ? null : cat)}
              className={`rounded-full px-3 py-1 text-xs font-medium transition-colors ${
                selectedCategory === cat
                  ? "bg-accent text-white"
                  : "bg-surface-muted text-ink-muted hover:text-ink"
              }`}
            >
              {cat}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
