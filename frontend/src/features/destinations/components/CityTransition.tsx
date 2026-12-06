import { AnimatePresence, motion } from "framer-motion";
import { ArrowRight, MapPin } from "lucide-react";
import { useEffect, useState } from "react";
import { loadCityHeroImage } from "../data/cityScenes";
import type { CityRecord } from "../types";

interface CityTransitionProps {
  origin: CityRecord;
  destination?: CityRecord;
}

function CityPanel({
  city,
  role,
}: {
  city: CityRecord;
  role: "Origin" | "Destination";
}) {
  const [heroUrl, setHeroUrl] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    loadCityHeroImage(city.id).then((url) => {
      if (active) setHeroUrl(url);
    });
    return () => {
      active = false;
    };
  }, [city.id]);

  return (
    <div
      className={`relative flex flex-col justify-between overflow-hidden rounded-2xl bg-gradient-to-br ${city.heroGradient} p-6 text-white shadow-elevated`}
    >
      {heroUrl && (
        <img
          src={heroUrl}
          alt={`${city.name} — ${city.landmarks[0] ?? city.name}`}
          className="pointer-events-none absolute inset-0 h-full w-full object-cover opacity-35 mix-blend-luminosity"
        />
      )}
      <div className="relative z-10 flex items-center justify-between">
        <span className="inline-flex items-center gap-1.5 rounded-full bg-white/15 px-3 py-1 text-xs font-medium uppercase tracking-wider backdrop-blur-sm">
          <MapPin className="h-3.5 w-3.5" />
          {role}
        </span>
        <span className="text-xs font-medium text-white/75">{city.state}</span>
      </div>

      <div className="mt-6">
        <h2 className="font-display text-3xl font-semibold tracking-tight sm:text-4xl">
          {city.name}
        </h2>
        <p className="mt-2 max-w-md text-sm leading-relaxed text-white/85">
          {city.description}
        </p>
      </div>

      <div className="mt-6 flex flex-wrap gap-2">
        {city.landmarks.map((landmark) => (
          <span
            key={landmark}
            className="rounded-lg bg-white/10 px-2.5 py-1 text-xs font-medium text-white/95 ring-1 ring-white/15"
          >
            {landmark}
          </span>
        ))}
      </div>

      <div className="relative mt-3 flex flex-wrap items-center gap-1.5" aria-label="Regional languages">
        <span className="mr-1 text-[10px] font-semibold uppercase tracking-wider text-white/55">
          Languages
        </span>
        {city.languages.map((language) => (
          <span
            key={language}
            className="rounded-full border border-white/15 bg-stone-950/30 px-2 py-0.5 text-[10px] text-white/75"
          >
            {language}
          </span>
        ))}
      </div>
    </div>
  );
}

export function CityTransition({ origin, destination }: CityTransitionProps) {
  return (
    <AnimatePresence mode="wait">
      {destination ? (
        <motion.div
          key={`${origin.id}-${destination.id}`}
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -8 }}
          transition={{ duration: 0.3, ease: "easeOut" }}
          className="relative grid gap-4 md:grid-cols-2"
        >
          <CityPanel city={origin} role="Origin" />
          <div className="pointer-events-none absolute left-1/2 top-1/2 z-10 hidden -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full border border-white/30 bg-surface p-2.5 text-accent shadow-elevated md:flex">
            <ArrowRight className="h-5 w-5" />
          </div>
          <CityPanel city={destination} role="Destination" />
        </motion.div>
      ) : (
        <motion.div
          key={origin.id}
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -8 }}
          transition={{ duration: 0.3, ease: "easeOut" }}
        >
          <CityPanel city={origin} role="Origin" />
        </motion.div>
      )}
    </AnimatePresence>
  );
}
