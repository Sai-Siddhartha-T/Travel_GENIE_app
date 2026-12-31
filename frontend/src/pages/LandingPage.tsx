import { useQuery } from "@tanstack/react-query";
import { AnimatePresence, motion } from "framer-motion";
import gsap from "gsap";
import { ArrowLeftRight, ArrowRight, Layers, MapPin, Search } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { listAllDestinations } from "../api/platform";
import { Button } from "../components/ui/Button";
import { useChitragupt } from "../features/chitragupt/ChitraguptProvider";
import { CityVfxStage } from "../features/destinations/components/CityVfxStage";
import { CITIES, TRAVEL_CATEGORIES, getCityFamousPlaces } from "../features/destinations/data/cities";
import { getCitySceneConfig, loadCityHeroImage } from "../features/destinations/data/cityScenes";
import { useCitySelection } from "../features/destinations/hooks/useCitySelection";
import type { TravelCategory } from "../features/destinations/types";
import {
  PlanningModeSwitcher,
  type PlanningMode,
} from "../features/trips/components/PlanningModesPanel";
import { useI18n } from "../i18n/translations";

export function LandingPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { discoverCitySelection } = useChitragupt();
  const {
    origin,
    destination,
    originId,
    destinationId,
    selectOrigin,
    selectDestination,
    swapCities,
  } = useCitySelection();

  useEffect(() => {
    const qOrigin = searchParams.get("origin");
    const qDest = searchParams.get("destination");
    if (qOrigin) {
      const matchOrigin = CITIES.find(
        (c) => c.name.toLowerCase() === qOrigin.toLowerCase() || c.id.toLowerCase() === qOrigin.toLowerCase()
      );
      if (matchOrigin) selectOrigin(matchOrigin.id);
    }
    if (qDest) {
      const matchDest = CITIES.find(
        (c) => c.name.toLowerCase() === qDest.toLowerCase() || c.id.toLowerCase() === qDest.toLowerCase()
      );
      if (matchDest) selectDestination(matchDest.id);
    }
  }, [searchParams, selectOrigin, selectDestination]);

  useEffect(() => {
    if (!discoverCitySelection) return;
    const aliasMap: Record<string, string> = {
      mysuru: "mysore",
      bengaluru: "bengaluru",
      bangalore: "bengaluru",
      puducherry: "pondicherry",
    };
    const findCity = (raw: string) => {
      const q = raw.toLowerCase();
      const alt = aliasMap[q] ?? q;
      return CITIES.find(
        (c) =>
          c.name.toLowerCase() === q ||
          c.id.toLowerCase() === q ||
          c.name.toLowerCase() === alt ||
          c.id.toLowerCase() === alt
      );
    };
    const matchOrigin = findCity(discoverCitySelection.origin);
    const matchDest = findCity(discoverCitySelection.destination);
    if (matchOrigin) selectOrigin(matchOrigin.id);
    if (matchDest) selectDestination(matchDest.id);
  }, [discoverCitySelection, selectOrigin, selectDestination]);

  const [drawerOpen, setDrawerOpen] = useState(false);
  const [planningMode, setPlanningMode] = useState<PlanningMode>("city_to_city");
  const [withinCityName, setWithinCityName] = useState("Pune");
  const [searchQuery, setSearchQuery] = useState("");
  const allDestQuery = useQuery({
    queryKey: ["all-destinations"],
    queryFn: listAllDestinations,
    staleTime: 10 * 60 * 1000,
  });
  const allFiftyDestinations = allDestQuery.data?.items ?? [];
  const [selectedCategory, setSelectedCategory] = useState<TravelCategory | null>(null);
  const [originHero, setOriginHero] = useState<string | null>(null);
  const [destHero, setDestHero] = useState<string | null>(null);
  const heroContentRef = useRef<HTMLDivElement | null>(null);
  const { t } = useI18n();

  const originPlaces = useMemo(() => getCityFamousPlaces(origin), [origin]);

  useEffect(() => {
    let active = true;
    loadCityHeroImage(origin.id).then((u) => active && setOriginHero(u));
    return () => {
      active = false;
    };
  }, [origin.id]);

  useEffect(() => {
    let active = true;
    if (!destination) {
      setDestHero(null);
      return;
    }
    loadCityHeroImage(destination.id).then((u) => active && setDestHero(u));
    return () => {
      active = false;
    };
  }, [destination]);

  useEffect(() => {
    const el = heroContentRef.current;
    if (!el) return;
    const ctx = gsap.context(() => {
      gsap.fromTo(
        el.querySelectorAll(".hero-stagger"),
        { y: 20, opacity: 0 },
        { y: 0, opacity: 1, duration: 0.65, stagger: 0.08, ease: "power3.out", overwrite: "auto" }
      );
    }, el);
    return () => ctx.revert();
  }, [origin.id, destination?.id]);

  const filteredCities = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return CITIES.filter((city) => {
      if (selectedCategory && !city.categories.includes(selectedCategory)) return false;
      if (!q) return true;
      return (
        city.name.toLowerCase().includes(q) ||
        city.state.toLowerCase().includes(q) ||
        city.landmarks.some((l) => l.toLowerCase().includes(q)) ||
        city.keywords.some((k) => k.toLowerCase().includes(q))
      );
    });
  }, [searchQuery, selectedCategory]);

  const activeScene = getCitySceneConfig((destination ?? origin).id);

  const handlePlanTrip = () => {
    if (planningMode === "within_city") {
      navigate(`/plan?mode=within_city&destination=${encodeURIComponent(withinCityName)}`);
      return;
    }
    if (planningMode === "multi_destination") {
      navigate("/plan?mode=multi_destination");
      return;
    }
    if (!destination) return;
    navigate(
      `/plan?origin=${encodeURIComponent(origin.name)}&destination=${encodeURIComponent(destination.name)}`
    );
  };

  return (
    <div className="relative isolate min-h-[calc(100vh-4rem)] w-full overflow-hidden bg-stone-950 text-white">
      {/* Edge-to-edge full-screen VFX City Showcase Backdrop */}
      <div className="absolute inset-0 z-0 grid w-full grid-cols-1 md:grid-cols-2">
        <div className={destination ? "relative h-full w-full" : "relative h-full w-full md:col-span-2"}>
          <CityVfxStage
            key={`origin-${origin.id}`}
            city={origin}
            role="Origin"
            fallbackHero={originHero}
            paired={Boolean(destination)}
          />
        </div>

        {destination && (
          <div className="relative hidden h-full w-full border-l border-white/15 md:block">
            <CityVfxStage
              key={`dest-${destination.id}`}
              city={destination}
              role="Destination"
              fallbackHero={destHero}
              paired
            />
          </div>
        )}
      </div>

      {/* Foreground Glass Travel OS Controls */}
      <div className="pointer-events-none relative z-10 mx-auto flex min-h-[calc(100vh-4rem)] max-w-7xl flex-col justify-between px-6 py-7 sm:px-8">
        <div className="pointer-events-auto flex flex-wrap items-center justify-end gap-3">
          <button
            type="button"
            onClick={() => setDrawerOpen((v) => !v)}
            className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-stone-950/70 px-4 py-1.5 text-xs font-medium text-white backdrop-blur-md transition-colors hover:bg-stone-800/80"
          >
            <Layers className="h-3.5 w-3.5 text-emerald-400" />
            {drawerOpen ? t.closeMatrix : t.browseCities}
          </button>
        </div>

        <div
          ref={heroContentRef}
          className={`pointer-events-auto my-auto space-y-6 py-6 ${destination ? "pb-48 md:pb-52" : ""}`}
        >
          <div className="tg-glass-card max-w-3xl space-y-3 rounded-2xl border border-white/60 bg-white/25 px-6 py-5 text-slate-950 ring-1 ring-slate-950/15 shadow-[inset_0_1px_0_rgba(255,255,255,0.75),0_10px_32px_rgba(15,23,42,0.18)] backdrop-blur-md">
            <div className="hero-stagger flex flex-wrap items-center gap-2 text-xs font-bold uppercase tracking-widest text-emerald-900">
              <MapPin className="h-3.5 w-3.5" />
              <span>
                {origin.name}, {origin.state}
              </span>
              {destination && (
                <>
                  <ArrowRight className="h-3.5 w-3.5" />
                  <span>
                    {destination.name}, {destination.state}
                  </span>
                </>
              )}
            </div>
            <h1 className="hero-stagger font-display text-4xl font-bold tracking-tight text-slate-950 sm:text-5xl">
              {destination ? `${origin.name} to ${destination.name}` : `${origin.name} — Travel Operating System`}
            </h1>
            <p className="hero-stagger max-w-2xl text-sm font-medium leading-relaxed text-slate-950 sm:text-base">
              {destination ? destination.description : origin.description}
            </p>
            <p className="hero-stagger text-xs font-medium text-slate-950">
              {(destination ?? origin).visualTheme}
              <span className="px-2 text-slate-700">•</span>
              {(destination ?? origin).languages.join(" · ")}
            </p>

            {/* Single-city 4 famous places photo cards when no destination is selected yet */}
            {!destination && (
              <div className="hero-stagger grid max-w-4xl grid-cols-2 gap-3 pt-2 sm:grid-cols-4">
                {originPlaces.map((place, idx) => (
                  <div
                    key={place.name}
                    className="group overflow-hidden rounded-xl border border-white/15 bg-stone-950/75 shadow-2xl backdrop-blur-md transition-transform duration-300 hover:-translate-y-1"
                  >
                    <div className="relative h-24 w-full overflow-hidden bg-stone-900">
                      <img
                        src={place.image}
                        alt={place.name}
                        onError={(e) => {
                          if (originHero && e.currentTarget.src !== originHero) {
                            e.currentTarget.src = originHero;
                          }
                        }}
                        className="h-full w-full object-cover transition-transform duration-700 group-hover:scale-110"
                      />
                      <div className="absolute inset-0 bg-gradient-to-t from-stone-950 via-stone-950/25 to-transparent" />
                      <span className="absolute left-2 top-2 rounded-full bg-stone-950/70 px-2 py-0.5 text-[9px] font-semibold uppercase tracking-wider text-emerald-400">
                        0{idx + 1}
                      </span>
                    </div>
                    <div className="px-2.5 py-2">
                      <p className="truncate font-display text-xs font-semibold text-white">{place.name}</p>
                      <p className="text-[10px] text-white/60">{place.category}</p>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Planning Mode Selector on Landing Page */}
          <div className="w-full">
            <PlanningModeSwitcher mode={planningMode} onChange={setPlanningMode} />
          </div>

          {/* Floating Glass Command Bar */}
          <div className="tg-glass-card rounded-2xl border border-white/60 bg-white/20 p-4 text-slate-950 ring-1 ring-slate-950/15 shadow-[inset_0_1px_0_rgba(255,255,255,0.75),inset_0_-1px_0_rgba(15,23,42,0.08),0_10px_32px_rgba(15,23,42,0.18)] backdrop-blur-md">
            {planningMode === "city_to_city" ? (
            <div className="grid gap-3 md:grid-cols-[1fr_auto_1fr_auto] md:items-end">
              <div className="flex flex-col gap-1">
                <label
                  htmlFor="os-origin"
                  className="text-[11px] font-semibold uppercase tracking-wider text-slate-700"
                >
                  {t.origin}
                </label>
                <select
                  id="os-origin"
                  value={originId}
                  onChange={(e) => selectOrigin(e.target.value)}
                  className="rounded-lg border border-white/60 bg-white/80 px-3 py-2.5 text-sm font-medium text-slate-900 focus:border-emerald-700 focus:outline-none"
                >
                  {CITIES.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}, {c.state}
                    </option>
                  ))}
                </select>
              </div>

              <button
                type="button"
                onClick={swapCities}
                disabled={!destinationId}
                aria-label="Swap origin and destination"
                className="inline-flex h-[42px] w-[42px] items-center justify-center rounded-lg border border-white/60 bg-white/80 text-slate-900 transition-colors hover:bg-white disabled:cursor-not-allowed disabled:opacity-40"
              >
                <ArrowLeftRight className="h-4 w-4" />
              </button>

              <div className="flex flex-col gap-1">
                <label
                  htmlFor="os-dest"
                  className="text-[11px] font-semibold uppercase tracking-wider text-slate-700"
                >
                  {t.destination}
                </label>
                <select
                  id="os-dest"
                  value={destinationId ?? ""}
                  onChange={(e) => selectDestination(e.target.value || null)}
                  className="rounded-lg border border-white/60 bg-white/80 px-3 py-2.5 text-sm font-medium text-slate-900 focus:border-emerald-700 focus:outline-none"
                >
                  <option value="">Select destination...</option>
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
                onClick={handlePlanTrip}
                disabled={!destinationId}
                className={`w-full md:w-auto ${
                  discoverCitySelection?.launching
                    ? "ring-4 ring-emerald-400/80 scale-105 transition-transform"
                    : ""
                }`}
              >
                {discoverCitySelection?.launching ? "Launching..." : t.launchTripOs}
              </Button>
            </div>
            ) : planningMode === "within_city" ? (
            <div className="grid gap-3 md:grid-cols-[1fr_auto] md:items-end">
              <div className="flex flex-col gap-1">
                <label
                  htmlFor="os-within-city"
                  className="text-[11px] font-semibold uppercase tracking-wider text-slate-700"
                >
                  Choose City to Explore
                </label>
                <select
                  id="os-within-city"
                  value={withinCityName}
                  onChange={(e) => {
                    const nextName = e.target.value;
                    setWithinCityName(nextName);
                    const match = CITIES.find((c) => c.name.toLowerCase() === nextName.toLowerCase());
                    if (match) selectOrigin(match.id);
                  }}
                  className="rounded-lg border border-white/60 bg-white/80 px-3 py-2.5 text-sm font-medium text-slate-900 focus:border-emerald-700 focus:outline-none"
                >
                  {allFiftyDestinations.length > 0
                    ? allFiftyDestinations.map((d) => (
                        <option key={d.id} value={d.name}>
                          {d.name}, {d.state}
                        </option>
                      ))
                    : CITIES.map((c) => (
                        <option key={c.id} value={c.name}>
                          {c.name}, {c.state}
                        </option>
                      ))}
                </select>
              </div>
              <Button variant="primary" size="lg" onClick={handlePlanTrip} className="w-full md:w-auto">
                Explore {withinCityName}
              </Button>
            </div>
            ) : (
            <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
              <p className="text-sm font-semibold text-slate-950">
                Plan a connected journey across 2 to 10 Indian destinations in order.
              </p>
              <Button variant="primary" size="lg" onClick={handlePlanTrip} className="w-full md:w-auto">
                Start Multi-City Trip
              </Button>
            </div>
            )}
          </div>

          <AnimatePresence>
            {drawerOpen && (
              <motion.div
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: 8 }}
                className="tg-glass-card space-y-4 rounded-2xl border border-white/60 bg-white/20 p-5 text-slate-950 ring-1 ring-slate-950/15 shadow-[inset_0_1px_0_rgba(255,255,255,0.75),inset_0_-1px_0_rgba(15,23,42,0.08),0_10px_32px_rgba(15,23,42,0.18)] backdrop-blur-md"
              >
                <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                  <div className="relative max-w-sm flex-1">
                    <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-white/50" />
                    <input
                      type="search"
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                      placeholder={`Filter ${CITIES.length} Indian cities...`}
                      aria-label={`Filter ${CITIES.length} Indian cities`}
                      className="w-full rounded-lg border border-white/15 bg-stone-900 py-2 pl-9 pr-3 text-sm text-white placeholder:text-white/45 focus:border-emerald-400 focus:outline-none"
                    />
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {TRAVEL_CATEGORIES.map((cat) => (
                      <button
                        key={cat}
                        type="button"
                        onClick={() => setSelectedCategory(selectedCategory === cat ? null : cat)}
                        className={`rounded-full px-3 py-1 text-xs font-medium transition-colors ${
                          selectedCategory === cat
                            ? "bg-accent text-white"
                            : "bg-white/10 text-white/75 hover:text-white"
                        }`}
                      >
                        {cat}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="grid max-h-64 gap-2 overflow-y-auto sm:grid-cols-2 md:grid-cols-4">
                  {filteredCities.map((c) => (
                    <button
                      key={c.id}
                      type="button"
                      onClick={() => {
                        if (c.id !== originId) selectDestination(c.id);
                        setDrawerOpen(false);
                      }}
                      className={`rounded-xl border p-3 text-left transition-colors ${
                        c.id === destinationId
                          ? "border-emerald-400 bg-emerald-950/60"
                          : "border-white/10 bg-white/5 hover:bg-white/10"
                      }`}
                    >
                      <p className="text-sm font-semibold text-white">{c.name}</p>
                      <p className="text-[11px] text-white/60">{c.state}</p>
                    </button>
                  ))}
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        <p className="text-[11px] text-white/55">
          {origin.name} ({activeScene?.artist ?? "Travel-Genie"} • {activeScene?.license ?? "Licensed"})
        </p>
      </div>
    </div>
  );
}
