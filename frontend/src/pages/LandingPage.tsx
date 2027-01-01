import { useQuery } from "@tanstack/react-query";
import { AnimatePresence, motion } from "framer-motion";
import gsap from "gsap";
import { ArrowLeft, ArrowLeftRight, ArrowRight, Layers, MapPin, Plus, Search, Trash2 } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { listAllDestinations } from "../api/platform";
import { Button } from "../components/ui/Button";
import { useChitragupt } from "../features/chitragupt/ChitraguptProvider";
import { resolveFrontendCity } from "../features/chitragupt/screenState";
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
  const { discoverCitySelection, reportScreenState, lastUIControlEvent } = useChitragupt();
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
      const matchOrigin = resolveFrontendCity(CITIES, qOrigin);
      if (matchOrigin) selectOrigin(matchOrigin.id);
    }
    if (qDest) {
      const matchDest = resolveFrontendCity(CITIES, qDest);
      if (matchDest) selectDestination(matchDest.id);
    }
  }, [searchParams, selectOrigin, selectDestination]);

  useEffect(() => {
    if (!discoverCitySelection) return;
    const matchOrigin = resolveFrontendCity(CITIES, discoverCitySelection.origin);
    const matchDest = resolveFrontendCity(CITIES, discoverCitySelection.destination);
    if (matchOrigin) selectOrigin(matchOrigin.id);
    if (matchDest) selectDestination(matchDest.id);
  }, [discoverCitySelection, selectOrigin, selectDestination]);

  const [drawerOpen, setDrawerOpen] = useState(false);
  const [planningMode, setPlanningMode] = useState<PlanningMode>("city_to_city");
  const [withinCityId, setWithinCityId] = useState<string>("pune");
  const [multiStopIds, setMultiStopIds] = useState<string[]>(["pune", "goa", "kochi"]);
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedCategory, setSelectedCategory] = useState<TravelCategory | null>(null);
  const allDestQuery = useQuery({
    queryKey: ["all-destinations"],
    queryFn: listAllDestinations,
    staleTime: 10 * 60 * 1000,
  });
  const maxMultiStops = allDestQuery.data?.max_multi_destinations ?? 10;

  const [originHero, setOriginHero] = useState<string | null>(null);
  const [destHero, setDestHero] = useState<string | null>(null);
  const [multiHeroes, setMultiHeroes] = useState<Record<string, string | null>>({});
  const heroContentRef = useRef<HTMLDivElement | null>(null);
  const drawerRef = useRef<HTMLDivElement | null>(null);
  const { t } = useI18n();

  useEffect(() => {
    if (drawerOpen) {
      requestAnimationFrame(() => {
        drawerRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
      });
    }
  }, [drawerOpen]);

  const withinCity = useMemo(
    () => CITIES.find((c) => c.id === withinCityId) ?? CITIES[0]!,
    [withinCityId]
  );
  const multiCities = useMemo(
    () => multiStopIds.map((id) => CITIES.find((c) => c.id === id) ?? CITIES[0]!),
    [multiStopIds]
  );
  const originPlaces = useMemo(() => getCityFamousPlaces(origin), [origin]);

  useEffect(() => {
    let active = true;
    loadCityHeroImage(planningMode === "within_city" ? withinCity.id : origin.id).then(
      (u) => active && setOriginHero(u)
    );
    return () => {
      active = false;
    };
  }, [origin.id, withinCity.id, planningMode]);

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
    if (planningMode !== "multi_destination") return;
    let active = true;
    for (const c of multiCities) {
      if (multiHeroes[c.id] !== undefined) continue;
      loadCityHeroImage(c.id).then((u) => {
        if (active) setMultiHeroes((prev) => ({ ...prev, [c.id]: u }));
      });
    }
    return () => {
      active = false;
    };
  }, [planningMode, multiCities, multiHeroes]);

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
  }, [origin.id, destination?.id, withinCity.id, planningMode, multiStopIds.length]);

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

  const activeCity =
    planningMode === "within_city"
      ? withinCity
      : planningMode === "multi_destination"
      ? (multiCities[0] ?? origin)
      : (destination ?? origin);
  const activeScene = getCitySceneConfig(activeCity.id);

  const handlePlanTrip = () => {
    if (planningMode === "within_city") {
      navigate(`/plan?mode=within_city&destination=${encodeURIComponent(withinCity.name)}`);
      return;
    }
    if (planningMode === "multi_destination") {
      const encoded = multiCities.map((c) => `${encodeURIComponent(c.name)}:2`).join(",");
      navigate(`/plan?mode=multi_destination&stops=${encoded}`);
      return;
    }
    if (!destination) return;
    navigate(
      `/plan?origin=${encodeURIComponent(origin.name)}&destination=${encodeURIComponent(destination.name)}`
    );
  };

  const addMultiStop = () => {
    if (multiStopIds.length >= maxMultiStops) return;
    const used = new Set(multiStopIds);
    const next = CITIES.find((c) => !used.has(c.id)) ?? CITIES[0]!;
    setMultiStopIds((prev) => [...prev, next.id]);
  };

  const showBottomCards =
    planningMode === "within_city" ||
    planningMode === "multi_destination" ||
    Boolean(destination);

  // Report live Discover OS state to Chitragupt (PII-free)
  useEffect(() => {
    reportScreenState({
      page: "discover",
      planning_mode: planningMode,
      origin: planningMode === "within_city" ? null : origin.name,
      destination:
        planningMode === "within_city"
          ? withinCity.name
          : (destination?.name ?? null),
      multi_city_stops:
        planningMode === "multi_destination"
          ? multiCities.map((c) => ({ id: c.id, destination: c.name, stay_days: 2 }))
          : undefined,
      drawer_open: drawerOpen,
      search_query: searchQuery || undefined,
    });
  }, [
    destination?.name,
    drawerOpen,
    multiCities,
    origin.name,
    planningMode,
    reportScreenState,
    searchQuery,
    withinCity.name,
  ]);

  // Execute live Chitragupt micro-controls on Discover OS
  useEffect(() => {
    if (!lastUIControlEvent) return;
    const { action } = lastUIControlEvent;
    const p = action.payload ?? {};
    if (action.type === "set_planning_mode" && p.mode) {
      const nextMode = p.mode as PlanningMode;
      setPlanningMode(nextMode);
      if (p.origin) {
        const mo = resolveFrontendCity(CITIES, String(p.origin));
        if (mo) selectOrigin(mo.id);
      }
      if (p.destination) {
        const md = resolveFrontendCity(CITIES, String(p.destination));
        if (md) {
          if (nextMode === "within_city") setWithinCityId(md.id);
          else selectDestination(md.id);
        }
      }
    } else if (action.type === "set_multi_city_stops" && Array.isArray(p.stops)) {
      const ids = (p.stops as Array<{ id?: string; destination?: string }>)
        .map((s) => resolveFrontendCity(CITIES, s.id ?? s.destination)?.id)
        .filter(Boolean) as string[];
      if (ids.length >= 2) {
        setPlanningMode("multi_destination");
        setMultiStopIds(ids.slice(0, maxMultiStops));
      }
    } else if (action.type === "patch_screen_form") {
      const fk = String(p.field ?? "");
      const fv = p.value;
      if (fk === "origin") {
        const mo = resolveFrontendCity(CITIES, String(fv));
        if (mo) selectOrigin(mo.id);
      } else if (fk === "destination") {
        const md = resolveFrontendCity(CITIES, String(fv));
        if (md) {
          if (planningMode === "within_city") setWithinCityId(md.id);
          else selectDestination(md.id);
        }
      } else if (fk === "within_city") {
        const mw = resolveFrontendCity(CITIES, String(fv));
        if (mw) setWithinCityId(mw.id);
      } else if (fk === "search_query") {
        setSearchQuery(String(fv ?? ""));
        setDrawerOpen(true);
      } else if (fk === "category_filter") {
        const rawCat = String(fv ?? "");
        const hit = TRAVEL_CATEGORIES.find((c) => c.toLowerCase() === rawCat.toLowerCase()) ?? null;
        setSelectedCategory(hit);
        setDrawerOpen(true);
      }
    } else if (action.type === "trigger_ui_control") {
      const ctrl = String(p.control ?? "");
      if (ctrl === "swap_cities" && destinationId) swapCities();
      else if (ctrl === "toggle_browse_cities") setDrawerOpen((v) => !v);
      else if (ctrl === "open_browse_cities") setDrawerOpen(true);
      else if (ctrl === "close_browse_cities") setDrawerOpen(false);
      else if (ctrl === "launch_trip_os") handlePlanTrip();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lastUIControlEvent?.id]);

  return (
    <div className="relative isolate min-h-[calc(100vh-4rem)] w-full overflow-hidden bg-stone-950 text-white">
      {/* Edge-to-edge full-screen VFX City Showcase Backdrop — adapts to chosen mode! */}
      {planningMode === "within_city" ? (
        <div className="absolute inset-0 z-0 w-full">
          <CityVfxStage
            key={`within-${withinCity.id}`}
            city={withinCity}
            role="Explore"
            fallbackHero={originHero}
            paired
          />
        </div>
      ) : planningMode === "multi_destination" ? (
        <div
          className="absolute inset-0 z-0 grid h-full w-full"
          style={{
            gridTemplateColumns: `repeat(${
              multiCities.length <= 4
                ? multiCities.length
                : multiCities.length <= 6
                ? 3
                : multiCities.length <= 8
                ? 4
                : 5
            }, minmax(0, 1fr))`,
            gridTemplateRows: `repeat(${multiCities.length <= 4 ? 1 : 2}, minmax(0, 1fr))`,
          }}
        >
          {multiCities.map((city, idx) => (
            <div
              key={`multi-${idx}-${city.id}`}
              className={`relative h-full w-full ${idx > 0 ? "border-l border-t border-white/15" : ""}`}
            >
              <CityVfxStage
                city={city}
                role={`Stop ${idx + 1}`}
                fallbackHero={multiHeroes[city.id] ?? null}
                paired
                compact={multiCities.length >= 3}
              />
            </div>
          ))}
        </div>
      ) : (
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
      )}

      {/* Foreground Glass Travel OS Controls */}
      <div className="pointer-events-none relative z-10 mx-auto flex min-h-[calc(100vh-4rem)] max-w-7xl flex-col justify-between px-4 py-6 sm:px-8 sm:py-7">
        <div className="pointer-events-auto flex flex-wrap items-center justify-between gap-2">
          <p className="hidden rounded-full border border-white/15 bg-stone-950/55 px-3 py-1 text-[10px] font-medium text-white/85 backdrop-blur-md sm:inline-flex">
            {activeCity.name} ({activeScene?.artist ?? "Travel-Genie"} • {activeScene?.license ?? "Licensed"})
          </p>
          <button
            type="button"
            onClick={() => setDrawerOpen((v) => !v)}
            className="ms-auto inline-flex items-center gap-2 rounded-full border border-white/15 bg-stone-950/70 px-4 py-1.5 text-xs font-medium text-white backdrop-blur-md transition-colors hover:bg-stone-800/80"
          >
            <Layers className="h-3.5 w-3.5 text-emerald-400" />
            {drawerOpen ? t.closeMatrix : t.browseCities}
          </button>
        </div>

        <div
          ref={heroContentRef}
          className={`pointer-events-auto my-4 space-y-4 py-2 sm:my-auto sm:space-y-5 sm:py-6 ${showBottomCards ? "pb-64 sm:pb-68 md:pb-56" : "pb-28 sm:pb-20"}`}
        >
          <div className="tg-glass-card mx-auto w-full max-w-4xl space-y-3 rounded-2xl border border-white/60 bg-white/25 px-6 py-5 text-center text-slate-950 ring-1 ring-slate-950/15 shadow-[inset_0_1px_0_rgba(255,255,255,0.75),0_10px_32px_rgba(15,23,42,0.18)] backdrop-blur-md">
            <div className="hero-stagger flex flex-wrap items-center justify-center gap-2 text-xs font-bold uppercase tracking-widest text-emerald-900">
              <MapPin className="h-3.5 w-3.5" />
              {planningMode === "within_city" ? (
                <span>{withinCity.name}, {withinCity.state}</span>
              ) : planningMode === "multi_destination" ? (
                multiCities.map((c, idx) => (
                  <span key={`crumb-${idx}-${c.id}`} className="inline-flex items-center gap-1.5">
                    {idx > 0 && <ArrowRight className="h-3.5 w-3.5" />}
                    <span>{c.name}</span>
                  </span>
                ))
              ) : (
                <>
                  <span>{origin.name}, {origin.state}</span>
                  {destination && (
                    <>
                      <ArrowRight className="h-3.5 w-3.5" />
                      <span>{destination.name}, {destination.state}</span>
                    </>
                  )}
                </>
              )}
            </div>
            <h1 className="hero-stagger font-display text-4xl font-bold tracking-tight text-slate-950 sm:text-5xl">
              {planningMode === "within_city"
                ? `Explore ${withinCity.name}`
                : planningMode === "multi_destination"
                ? multiCities.map((c) => c.name).join(" → ")
                : destination
                ? `${origin.name} to ${destination.name}`
                : `${origin.name} — Explore India`}
            </h1>
            <p className="hero-stagger mx-auto max-w-2xl text-sm font-medium leading-relaxed text-slate-950 sm:text-base">
              {planningMode === "within_city"
                ? withinCity.description
                : planningMode === "multi_destination"
                ? `${multiCities.length} connected stops across India. Pick as many destinations as you want and we'll link each stop smoothly to the next.`
                : destination
                ? destination.description
                : origin.description}
            </p>
            <p className="hero-stagger text-xs font-medium text-slate-950">
              {planningMode === "within_city"
                ? `${withinCity.visualTheme} • ${withinCity.languages.join(" · ")}`
                : planningMode === "multi_destination"
                ? `${CITIES.length} destinations available • Showing all ${multiCities.length} selected city panels`
                : `${(destination ?? origin).visualTheme} • ${(destination ?? origin).languages.join(" · ")}`}
            </p>

            {/* Single-city 4 famous places photo cards when City-to-City has no destination picked yet */}
            {planningMode === "city_to_city" && !destination && (
              <div className="hero-stagger mx-auto grid max-w-4xl grid-cols-2 gap-3 pt-2 text-left sm:grid-cols-4">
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
                  className="text-[11px] font-bold uppercase tracking-wider text-slate-950"
                >
                  {t.origin} ({CITIES.length})
                </label>
                <select
                  id="os-origin"
                  name="origin"
                  value={originId}
                  onChange={(e) => selectOrigin(e.target.value)}
                  className="rounded-lg border border-white/60 bg-white/85 px-3 py-2.5 text-sm font-medium text-slate-900 focus:border-emerald-700 focus:outline-none"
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
                className="inline-flex h-[42px] w-[42px] items-center justify-center justify-self-center rounded-lg border border-white/60 bg-white/85 text-slate-900 transition-colors hover:bg-white disabled:cursor-not-allowed disabled:opacity-40 md:justify-self-auto"
              >
                <ArrowLeftRight className="h-4 w-4" />
              </button>

              <div className="flex flex-col gap-1">
                <label
                  htmlFor="os-dest"
                  className="text-[11px] font-bold uppercase tracking-wider text-slate-950"
                >
                  {t.destination} ({CITIES.length})
                </label>
                <select
                  id="os-dest"
                  name="destination"
                  value={destinationId ?? ""}
                  onChange={(e) => selectDestination(e.target.value || null)}
                  className="rounded-lg border border-white/60 bg-white/85 px-3 py-2.5 text-sm font-medium text-slate-900 focus:border-emerald-700 focus:outline-none"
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
                  Choose City to Explore ({CITIES.length} Indian Destinations)
                </label>
                <select
                  id="os-within-city"
                  value={withinCityId}
                  onChange={(e) => setWithinCityId(e.target.value)}
                  className="rounded-lg border border-white/60 bg-white/80 px-3 py-2.5 text-sm font-medium text-slate-900 focus:border-emerald-700 focus:outline-none"
                >
                  {CITIES.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}, {c.state}
                    </option>
                  ))}
                </select>
              </div>
              <Button variant="primary" size="lg" onClick={handlePlanTrip} className="w-full md:w-auto">
                Explore {withinCity.name}
              </Button>
            </div>
            ) : (
            <div className="space-y-3">
              <div className="flex flex-wrap items-center gap-2">
                {multiStopIds.map((id, idx) => (
                  <div
                    key={`stop-ctl-${idx}`}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-white/60 bg-white/65 px-2 py-1.5"
                  >
                    <span className="flex h-5 w-5 items-center justify-center rounded-full bg-emerald-900 text-[10px] font-bold text-white">
                      {idx + 1}
                    </span>
                    <select
                      aria-label={`Multi-city stop ${idx + 1}`}
                      value={id}
                      onChange={(e) =>
                        setMultiStopIds((prev) =>
                          prev.map((x, i) => (i === idx ? e.target.value : x))
                        )
                      }
                      className="rounded-md bg-transparent px-1 py-0.5 text-xs font-bold text-slate-950 focus:outline-none"
                    >
                      {CITIES.map((c) => (
                        <option key={c.id} value={c.id}>
                          {c.name}
                        </option>
                      ))}
                    </select>
                    {multiStopIds.length > 1 && idx > 0 && (
                      <button
                        type="button"
                        aria-label={`Move stop ${idx + 1} left`}
                        onClick={() =>
                          setMultiStopIds((prev) => {
                            const next = [...prev];
                            const tmp = next[idx - 1]!;
                            next[idx - 1] = next[idx]!;
                            next[idx] = tmp;
                            return next;
                          })
                        }
                        className="rounded p-0.5 text-slate-900 hover:bg-white/80"
                      >
                        <ArrowLeft className="h-3 w-3" />
                      </button>
                    )}
                    {multiStopIds.length > 1 && idx < multiStopIds.length - 1 && (
                      <button
                        type="button"
                        aria-label={`Move stop ${idx + 1} right`}
                        onClick={() =>
                          setMultiStopIds((prev) => {
                            const next = [...prev];
                            const tmp = next[idx + 1]!;
                            next[idx + 1] = next[idx]!;
                            next[idx] = tmp;
                            return next;
                          })
                        }
                        className="rounded p-0.5 text-slate-900 hover:bg-white/80"
                      >
                        <ArrowRight className="h-3 w-3" />
                      </button>
                    )}
                    {multiStopIds.length > 2 && (
                      <button
                        type="button"
                        aria-label={`Remove stop ${idx + 1}`}
                        onClick={() =>
                          setMultiStopIds((prev) => prev.filter((_, i) => i !== idx))
                        }
                        className="rounded p-0.5 text-rose-900 hover:bg-rose-100"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    )}
                    {idx < multiStopIds.length - 1 && (
                      <ArrowRight className="h-3.5 w-3.5 text-emerald-900" />
                    )}
                  </div>
                ))}
                {multiStopIds.length < maxMultiStops && (
                  <button
                    type="button"
                    onClick={addMultiStop}
                    className="inline-flex items-center gap-1 rounded-xl border border-dashed border-emerald-900/60 bg-white/40 px-3 py-1.5 text-xs font-bold text-emerald-950 hover:bg-white/65"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    Add City ({multiStopIds.length}/{maxMultiStops})
                  </button>
                )}
              </div>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-xs font-semibold text-slate-900">
                  Route: {multiCities.map((c) => c.name).join(" → ")}
                </p>
                <Button variant="primary" size="md" onClick={handlePlanTrip}>
                  Start Multi-City Trip
                  <ArrowRight className="h-4 w-4" />
                </Button>
              </div>
            </div>
            )}
          </div>

          <AnimatePresence>
            {drawerOpen && (
              <motion.div
                ref={drawerRef}
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: 8 }}
                className="tg-glass-card space-y-4 rounded-2xl border border-white/60 bg-white/35 p-5 text-slate-950 ring-1 ring-slate-950/15 shadow-[inset_0_1px_0_rgba(255,255,255,0.85),inset_0_-1px_0_rgba(15,23,42,0.08),0_10px_32px_rgba(15,23,42,0.18)] backdrop-blur-md"
              >
                <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                  <div className="relative max-w-sm flex-1">
                    <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-white/50" />
                    <input
                      id="os-city-search"
                      name="city-search"
                      type="search"
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                      placeholder={`Filter ${CITIES.length} Indian cities...`}
                      aria-label={`Filter ${CITIES.length} Indian cities`}
                      className="w-full rounded-lg border border-white/25 bg-stone-900/90 py-2 pl-9 pr-3 text-sm text-white placeholder:text-white/60 focus:border-emerald-400 focus:outline-none"
                    />
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {TRAVEL_CATEGORIES.map((cat) => (
                      <button
                        key={cat}
                        type="button"
                        onClick={() => setSelectedCategory(selectedCategory === cat ? null : cat)}
                        className={`rounded-full border px-3 py-1 text-xs font-semibold transition-colors ${
                          selectedCategory === cat
                            ? "border-emerald-300/60 bg-emerald-800 text-white shadow-sm"
                            : "border-white/25 bg-stone-950/85 text-white hover:bg-stone-900"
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
                          ? "border-emerald-400 bg-emerald-950/80"
                          : "border-white/20 bg-stone-950/60 hover:bg-stone-900/80"
                      }`}
                    >
                      <p className="text-sm font-semibold text-white">{c.name}</p>
                      <p className="text-[11px] text-white/80">{c.state}</p>
                    </button>
                  ))}
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        <p className="hidden text-[10px] font-medium text-white/75">
          {activeCity.name} ({activeScene?.artist ?? "Travel-Genie"} • {activeScene?.license ?? "Licensed"})
        </p>
      </div>
    </div>
  );
}
