import { useMutation } from "@tanstack/react-query";
import gsap from "gsap";
import { ArrowLeft, ArrowRight, Compass, MapPin } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { createTrip } from "../api/trips";
import { useChitragupt } from "../features/chitragupt/ChitraguptProvider";
import { resolveFrontendCity } from "../features/chitragupt/screenState";
import { CityVfxStage } from "../features/destinations/components/CityVfxStage";
import { CITIES } from "../features/destinations/data/cities";
import { loadCityHeroImage } from "../features/destinations/data/cityScenes";
import {
  MultiDestinationPlannerCard,
  PlanningModeSwitcher,
  WithinCityPlannerCard,
  type PlanningMode,
} from "../features/trips/components/PlanningModesPanel";
import { TripWizard } from "../features/trips/components/TripWizard";
import { WorkflowProgress } from "../features/trips/components/WorkflowProgress";
import { useI18n } from "../i18n/translations";
import type { TripCreateRequest } from "../types/api";

export function PlanTripPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const initialOrigin = searchParams.get("origin") ?? "Pune";
  const initialDestination = searchParams.get("destination") ?? "Hyderabad";
  const initialModeParam = searchParams.get("mode");
  const [planningMode, setPlanningMode] = useState<PlanningMode>(
    initialModeParam === "within_city" || initialModeParam === "multi_destination"
      ? initialModeParam
      : "city_to_city"
  );
  const [createdTripId, setCreatedTripId] = useState<string | null>(null);
  const [activeOriginName, setActiveOriginName] = useState(initialOrigin);
  const [activeDestName, setActiveDestName] = useState(initialDestination);
  const [originHero, setOriginHero] = useState<string | null>(null);
  const [destHero, setDestHero] = useState<string | null>(null);
  const headerRef = useRef<HTMLDivElement | null>(null);
  const { t } = useI18n();
  const {
    planDraft,
    autoFillPlacesNonce,
    downloadPlanNonce,
    reportScreenState,
    lastUIControlEvent,
  } = useChitragupt();

  // Sync URL query params whenever navigation updates them (not just initial mount)
  useEffect(() => {
    const qOrig = searchParams.get("origin");
    const qDest = searchParams.get("destination");
    const qMode = searchParams.get("mode");
    if (qOrig) {
      const mo = resolveFrontendCity(CITIES, qOrig);
      setActiveOriginName(mo?.name ?? qOrig);
    }
    if (qDest) {
      const md = resolveFrontendCity(CITIES, qDest);
      setActiveDestName(md?.name ?? qDest);
    }
    if (qMode === "within_city" || qMode === "multi_destination" || qMode === "city_to_city") {
      setPlanningMode(qMode);
    }
  }, [searchParams]);

  useEffect(() => {
    if (planDraft?.origin) {
      const mo = resolveFrontendCity(CITIES, planDraft.origin);
      setActiveOriginName(mo?.name ?? planDraft.origin);
    }
    if (planDraft?.destination) {
      const md = resolveFrontendCity(CITIES, planDraft.destination);
      setActiveDestName(md?.name ?? planDraft.destination);
    }
  }, [planDraft?._rev, planDraft?.origin, planDraft?.destination]);

  const originCity = useMemo(
    () => resolveFrontendCity(CITIES, activeOriginName) ?? CITIES[0]!,
    [activeOriginName]
  );
  const destCity = useMemo(
    () => resolveFrontendCity(CITIES, activeDestName) ?? CITIES[1]!,
    [activeDestName]
  );

  // Report live Plan & Launch page state to Chitragupt
  useEffect(() => {
    reportScreenState({
      page: "plan",
      planning_mode: planningMode,
      origin: planningMode === "city_to_city" ? originCity.name : null,
      destination: destCity.name,
    });
  }, [destCity.name, originCity.name, planningMode, reportScreenState]);

  // Execute live Chitragupt micro-controls on Plan & Launch
  useEffect(() => {
    if (!lastUIControlEvent) return;
    const { action } = lastUIControlEvent;
    const p = action.payload ?? {};
    if (action.type === "set_planning_mode" && p.mode) {
      setPlanningMode(p.mode as PlanningMode);
      if (p.origin) setActiveOriginName(String(p.origin));
      if (p.destination) setActiveDestName(String(p.destination));
    } else if (action.type === "set_multi_city_stops") {
      setPlanningMode("multi_destination");
    } else if (action.type === "patch_screen_form") {
      const fk = String(p.field ?? "");
      if (fk === "origin" && p.value) setActiveOriginName(String(p.value));
      if (fk === "destination" && p.value) setActiveDestName(String(p.value));
    } else if (action.type === "trigger_ui_control" && p.control === "swap_cities") {
      const nextOrig = destCity.name;
      const nextDest = originCity.name;
      setActiveOriginName(nextOrig);
      setActiveDestName(nextDest);
      navigate(
        `/plan?origin=${encodeURIComponent(nextOrig)}&destination=${encodeURIComponent(nextDest)}`,
        { replace: true }
      );
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lastUIControlEvent?.id]);

  useEffect(() => {
    let active = true;
    loadCityHeroImage(originCity.id).then((u) => active && setOriginHero(u));
    return () => {
      active = false;
    };
  }, [originCity.id]);

  useEffect(() => {
    let active = true;
    loadCityHeroImage(destCity.id).then((u) => active && setDestHero(u));
    return () => {
      active = false;
    };
  }, [destCity.id]);

  useEffect(() => {
    const el = headerRef.current;
    if (!el) return;
    const ctx = gsap.context(() => {
      gsap.fromTo(
        el.querySelectorAll(".plan-stagger"),
        { y: 16, opacity: 0 },
        { y: 0, opacity: 1, duration: 0.6, stagger: 0.08, ease: "power3.out", overwrite: "auto" }
      );
    }, el);
    return () => ctx.revert();
  }, [originCity.id, destCity.id]);

  const handleCitiesChange = useCallback((o: string, d: string) => {
    setActiveOriginName(o);
    setActiveDestName(d);
  }, []);

  const mutation = useMutation({
    mutationFn: (payload: TripCreateRequest) => createTrip(payload),
    onSuccess: (res) => {
      setCreatedTripId(res.trip_id);
    },
  });

  return (
    <div className="tg-glass-scope tg-theme-page relative isolate min-h-[calc(100vh-4rem)] w-full overflow-hidden bg-stone-950 text-white">
      {/* Edge-to-edge VFX backdrop adapted to the active planning mode */}
      {planningMode === "within_city" ? (
        <div className="pointer-events-none fixed inset-0 top-14 z-0 h-[calc(100vh-3.5rem)] w-full">
          <CityVfxStage
            key={`plan-within-${destCity.id}`}
            city={destCity}
            role="Explore"
            fallbackHero={destHero}
            paired
          />
        </div>
      ) : (
        <div className="pointer-events-none fixed inset-0 top-14 z-0 grid h-[calc(100vh-3.5rem)] w-full grid-cols-1 md:grid-cols-2">
          <div className="relative h-full w-full">
            <CityVfxStage
              key={`plan-origin-${originCity.id}`}
              city={originCity}
              role="Origin"
              fallbackHero={originHero}
              paired
            />
          </div>
          <div className="relative hidden h-full w-full border-l border-white/15 md:block">
            <CityVfxStage
              key={`plan-dest-${destCity.id}`}
              city={destCity}
              role="Destination"
              fallbackHero={destHero}
              paired
            />
          </div>
        </div>
      )}

      {/* Foreground Glass Wizard */}
      <div className="pointer-events-none relative z-10 mx-auto flex min-h-[calc(100vh-4rem)] max-w-7xl flex-col justify-between px-6 py-7 sm:px-8">
        <div className="pointer-events-auto flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() =>
                navigate(
                  `/?origin=${encodeURIComponent(originCity.name)}&destination=${encodeURIComponent(destCity.name)}`
                )
              }
              className="inline-flex items-center gap-1.5 rounded-full border border-white/60 bg-white/30 px-3.5 py-1.5 text-xs font-bold text-slate-950 backdrop-blur-md transition-colors hover:bg-white/45"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Back
            </button>
            <div className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-stone-950/70 px-3.5 py-1.5 text-xs font-medium text-white/90 backdrop-blur-md">
              <Compass className="h-3.5 w-3.5 text-emerald-400" />
              <span>Plan & Launch</span>
              <span className="text-white/40">|</span>
              <span className="text-white/75">Smart Trip Planner</span>
            </div>
          </div>
        </div>

        <div className="pointer-events-auto my-auto space-y-5 py-6 pb-48 md:pb-52">
          {createdTripId ? (
            <div className="tg-glass-card mx-auto max-w-2xl rounded-2xl border border-white/60 bg-white/25 p-6 text-slate-950 ring-1 ring-slate-950/15 shadow-[inset_0_1px_0_rgba(255,255,255,0.75),0_10px_32px_rgba(15,23,42,0.18)] backdrop-blur-md">
              <WorkflowProgress tripId={createdTripId} />
            </div>
          ) : (
            <>
              <PlanningModeSwitcher mode={planningMode} onChange={setPlanningMode} />

              {planningMode === "within_city" ? (
                <WithinCityPlannerCard defaultCity={activeDestName || "Pune"} />
              ) : planningMode === "multi_destination" ? (
                <MultiDestinationPlannerCard
                  initialStops={(() => {
                    const raw = searchParams.get("stops");
                    if (!raw) return undefined;
                    const parsed = raw
                      .split(",")
                      .map((entry, idx) => {
                        const [name, dStr] = entry.split(":");
                        const clean = (name ?? "").trim();
                        if (!clean) return null;
                        const days = Math.max(1, Number(dStr) || 2);
                        return {
                          destination: clean,
                          stay_days: days,
                          transport_mode_in: idx === 0 ? null : "FLIGHT",
                        };
                      })
                      .filter(Boolean) as Array<{
                        destination: string;
                        stay_days: number;
                        transport_mode_in: string | null;
                      }>;
                    return parsed.length >= 2 ? parsed : undefined;
                  })()}
                />
              ) : (
                <>
                  <div
                    ref={headerRef}
                    className="tg-glass-card mx-auto max-w-3xl space-y-2 rounded-2xl border border-white/60 bg-white/25 px-6 py-4 text-center text-slate-950 ring-1 ring-slate-950/15 shadow-[inset_0_1px_0_rgba(255,255,255,0.75),0_10px_32px_rgba(15,23,42,0.18)] backdrop-blur-md sm:text-left"
                  >
                    <div className="plan-stagger flex flex-wrap items-center justify-center gap-2 text-xs font-bold uppercase tracking-widest text-emerald-900 sm:justify-start">
                      <MapPin className="h-3.5 w-3.5" />
                      <span>
                        {originCity.name}, {originCity.state}
                      </span>
                      <ArrowRight className="h-3.5 w-3.5" />
                      <span>
                        {destCity.name}, {destCity.state}
                      </span>
                    </div>
                    <h1 className="plan-stagger font-display text-3xl font-bold tracking-tight text-slate-950 sm:text-4xl">
                      {t.planYourTrip}: {originCity.name} to {destCity.name}
                    </h1>
                    <p className="plan-stagger text-sm font-medium leading-relaxed text-slate-950">
                      {t.planSubtitle}
                    </p>
                  </div>

                  <TripWizard
                    initialOrigin={initialOrigin}
                    initialDestination={initialDestination}
                    externalDraft={planDraft}
                    autoFillNonce={autoFillPlacesNonce}
                    downloadNonce={downloadPlanNonce}
                    isSubmitting={mutation.isPending}
                    submitError={mutation.error ? mutation.error.message : null}
                    onSubmit={(payload) => mutation.mutate(payload)}
                    onCitiesChange={handleCitiesChange}
                  />
                </>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
