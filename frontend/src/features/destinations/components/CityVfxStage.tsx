import { AnimatePresence, motion } from "framer-motion";
import gsap from "gsap";
import { MapPin, Sparkles } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { getCityFamousPlaces } from "../data/cities";
import type { CityRecord } from "../types";

export function CityVfxStage({
  city,
  role,
  fallbackHero,
  paired,
  compact = false,
}: {
  city: CityRecord;
  role: string;
  fallbackHero: string | null;
  paired: boolean;
  compact?: boolean;
}) {
  const places = useMemo(() => getCityFamousPlaces(city), [city]);
  const [activeIdx, setActiveIdx] = useState(0);
  const cardsRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    setActiveIdx(0);
  }, [city.id]);

  // Continuous VFX swipe-up cycle through the 4 famous places
  useEffect(() => {
    const timer = window.setInterval(() => {
      setActiveIdx((prev) => (prev + 1) % places.length);
    }, 3400);
    return () => window.clearInterval(timer);
  }, [places.length, city.id]);

  // GSAP 3D perspective entrance for the 4 famous place cards
  useEffect(() => {
    const el = cardsRef.current;
    if (!el) return;
    const ctx = gsap.context(() => {
      gsap.fromTo(
        el.querySelectorAll(".vfx-place-card"),
        { y: 42, opacity: 0, rotateX: 16, scale: 0.94 },
        {
          y: 0,
          opacity: 1,
          rotateX: 0,
          scale: 1,
          duration: 0.8,
          stagger: 0.09,
          ease: "power3.out",
          overwrite: "auto",
        }
      );
    }, el);
    return () => ctx.revert();
  }, [city.id, paired]);

  const activePlace = places[activeIdx] ?? places[0];

  return (
    <div
      style={{ perspective: 1400 }}
      className="relative flex h-[calc(100vh-3.5rem)] w-full flex-col justify-end overflow-hidden bg-stone-950"
    >
      {/* Full-screen fitted VFX slideshow cycling through real photos of all 4 famous places */}
      <AnimatePresence mode="sync">
        {activePlace && (
          <motion.div
            key={`${city.id}-${activePlace.name}`}
            initial={{ opacity: 0, scale: 1 }}
            animate={{ opacity: 1, scale: 1 }}
            exit={{ opacity: 0, scale: 1 }}
            transition={{ duration: 0.9, ease: [0.22, 1, 0.36, 1] }}
            className="pointer-events-none absolute inset-0"
          >
            <img
              src={activePlace.image}
              alt={`${city.name} — ${activePlace.name}`}
              onError={(e) => {
                if (fallbackHero && e.currentTarget.src !== fallbackHero) {
                  e.currentTarget.src = fallbackHero;
                }
              }}
              className="h-full w-full object-cover object-center"
            />
          </motion.div>
        )}
      </AnimatePresence>

      {/* Atmospheric VFX gradient scrims + city accent light bloom */}
      <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-stone-950 via-stone-950/50 to-stone-950/35" />
      <div
        className="pointer-events-none absolute inset-0 opacity-40 mix-blend-screen"
        style={{
          background: `radial-gradient(circle at 50% 30%, ${city.accentColor}66 0%, transparent 65%)`,
        }}
      />

      {/* 4 Famous Places VFX 3D Swipe-Up Card Dock */}
      {paired && (
        <div ref={cardsRef} className={`relative z-10 mt-auto ${compact ? "px-3 pb-5 pt-16" : "px-5 pb-7 pt-24 sm:px-8"}`}>
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <span
              className="inline-flex items-center gap-1.5 rounded-full border bg-stone-950/75 px-3 py-1 text-[11px] font-semibold uppercase tracking-widest text-white backdrop-blur-md"
              style={{ borderColor: `${city.accentColor}99` }}
            >
              <MapPin className="h-3 w-3" style={{ color: city.accentColor }} />
              {role}: {city.name}{compact ? "" : `, ${city.state}`}
            </span>
            {!compact && (
              <span className="rounded-full bg-stone-950/60 px-2.5 py-0.5 text-[11px] font-medium text-white/75 backdrop-blur-sm">
                Now Showing: <strong className="text-white">{activePlace?.name}</strong>
              </span>
            )}
          </div>

          <div className={`grid gap-2 ${compact ? "grid-cols-2" : "grid-cols-2 lg:grid-cols-4 gap-2.5"}`}>
            {places.map((place, idx) => {
              const isActive = idx === activeIdx;
              return (
                <button
                  key={place.name}
                  type="button"
                  onClick={() => setActiveIdx(idx)}
                  className={`vfx-place-card group relative overflow-hidden rounded-xl border text-left transition-all duration-300 ${
                    isActive
                      ? "-translate-y-1.5 border-white/60 shadow-2xl ring-1 ring-white/30"
                      : "border-white/15 opacity-80 hover:-translate-y-0.5 hover:opacity-100"
                  }`}
                >
                  <div className={`relative w-full overflow-hidden bg-stone-900 ${compact ? "h-16" : "h-24 sm:h-28"}`}>
                    <img
                      src={place.image}
                      alt={place.name}
                      onError={(e) => {
                        if (fallbackHero && e.currentTarget.src !== fallbackHero) {
                          e.currentTarget.src = fallbackHero;
                        }
                      }}
                      className="h-full w-full object-cover object-center transition-transform duration-500"
                    />
                    <div className="absolute inset-0 bg-gradient-to-t from-stone-950 via-stone-950/35 to-transparent" />
                    <span className="absolute left-2 top-2 inline-flex items-center gap-1 rounded-full bg-stone-950/70 px-2 py-0.5 text-[9px] font-semibold uppercase tracking-wider text-white/90 backdrop-blur-sm">
                      0{idx + 1}
                      {isActive && <Sparkles className="h-2.5 w-2.5" style={{ color: city.accentColor }} />}
                    </span>
                  </div>
                  <div className="bg-stone-950/85 px-2.5 py-2 backdrop-blur-md">
                    <p className="truncate font-display text-xs font-semibold text-white">{place.name}</p>
                    <p className="text-[10px] text-white/60">{place.category}</p>
                    {isActive && (
                      <motion.div
                        key={`bar-${city.id}-${idx}`}
                        initial={{ scaleX: 0 }}
                        animate={{ scaleX: 1 }}
                        transition={{ duration: 3.4, ease: "linear" }}
                        style={{ originX: 0, backgroundColor: city.accentColor }}
                        className="mt-1.5 h-0.5 w-full rounded-full"
                      />
                    )}
                  </div>
                </button>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
