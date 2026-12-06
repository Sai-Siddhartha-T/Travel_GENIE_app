import { Button } from "../../../components/ui/Button";
import { Card } from "../../../components/ui/Card";
import type { CityRecord } from "../types";

interface CityCardProps {
  city: CityRecord;
  isOrigin: boolean;
  isDestination: boolean;
  onSelectOrigin: (id: string) => void;
  onSelectDestination: (id: string) => void;
}

export function CityCard({
  city,
  isOrigin,
  isDestination,
  onSelectOrigin,
  onSelectDestination,
}: CityCardProps) {
  return (
    <Card className="flex flex-col justify-between transition-shadow hover:shadow-elevated">
      <div>
        <div
          className={`mb-4 flex h-24 items-end rounded-lg bg-gradient-to-br ${city.heroGradient} p-3 text-white`}
        >
          <div>
            <p className="text-[11px] font-medium uppercase tracking-wider text-white/75">
              {city.state}
            </p>
            <h3 className="font-display text-xl font-semibold leading-tight">
              {city.name}
            </h3>
          </div>
        </div>

        <p className="text-sm leading-relaxed text-ink-muted">{city.description}</p>

        <div className="mt-3 flex flex-wrap gap-1.5">
          {city.landmarks.slice(0, 3).map((lm) => (
            <span
              key={lm}
              className="rounded-md bg-surface-muted px-2 py-0.5 text-xs font-medium text-ink"
            >
              {lm}
            </span>
          ))}
        </div>
      </div>

      <div className="mt-4 flex items-center gap-2 border-t border-border pt-3">
        <Button
          variant={isOrigin ? "primary" : "secondary"}
          size="sm"
          className="flex-1"
          onClick={() => onSelectOrigin(city.id)}
          disabled={isOrigin}
        >
          {isOrigin ? "Origin" : "Set Origin"}
        </Button>
        <Button
          variant={isDestination ? "primary" : "secondary"}
          size="sm"
          className="flex-1"
          onClick={() => onSelectDestination(city.id)}
          disabled={isOrigin || isDestination}
        >
          {isDestination ? "Destination" : "Set Destination"}
        </Button>
      </div>
    </Card>
  );
}
