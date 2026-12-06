import { useMutation } from "@tanstack/react-query";
import gsap from "gsap";
import { ArrowRight, Compass, MapPin } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { createTrip } from "../api/trips";
import { CityVfxStage } from "../features/destinations/components/CityVfxStage";
import { CITIES } from "../features/destinations/data/cities";
import { loadCityHeroImage } from "../features/destinations/data/cityScenes";
import { TripWizard } from "../features/trips/components/TripWizard";
import { WorkflowProgress } from "../features/trips/components/WorkflowProgress";
import { useI18n } from "../i18n/translations";
import type { TripCreateRequest } from "../types/api";

export function PlanTripPage() {
  const [searchParams] = useSearchParams();
  const initialOrigin = searchParams.get("origin") ?? "Pune";
  const initialDestination = searchParams.get("destination") ?? "Hyderabad";
  const [createdTripId, setCreatedTripId] = useState<string | null>(null);
  const [activeOriginName, setActiveOriginName] = useState(initialOrigin);
  const [activeDestName, setActiveDestName] = useState(initialDestination);
  const [originHero, setOriginHero] = useState<string | null>(null);
  const [destHero, setDestHero] = useState<string | null>(null);
  const headerRef = useRef<HTMLDivElement | null>(null);
  const { t } = useI18n();

  const originCity = useMemo(
    () =>
      CITIES.find((c) => c.name.toLowerCase() === activeOriginName.toLowerCase()) ??
      CITIES[0]!,
    [activeOriginName]
  );
  const destCity = useMemo(
    () =>
      CITIES.find((c) => c.name.toLowerCase() === activeDestName.toLowerCase()) ??
      CITIES[1]!,
    [activeDestName]
  );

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
      {/* Edge-to-edge VFX split backdrop for Origin & Destination */}
      <div className="absolute inset-0 z-0 grid w-full grid-cols-1 md:grid-cols-2">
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

      {/* Foreground Glass Wizard */}
      <div className="pointer-events-none relative z-10 mx-auto flex min-h-[calc(100vh-4rem)] max-w-7xl flex-col justify-between px-6 py-7 sm:px-8">
        <div className="pointer-events-auto flex flex-wrap items-center justify-between gap-3">
          <div className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-stone-950/70 px-3.5 py-1.5 text-xs font-medium text-white/90 backdrop-blur-md">
            <Compass className="h-3.5 w-3.5 text-emerald-400" />
            <span>Plan & Launch</span>
            <span className="text-white/40">|</span>
            <span className="text-white/75">OR-Tools CP-SAT Optimization</span>
          </div>
        </div>

        <div className="pointer-events-auto my-auto space-y-5 py-6 pb-48 md:pb-52">
          {createdTripId ? (
            <div className="mx-auto max-w-2xl rounded-2xl border border-white/15 bg-stone-950/85 p-6 shadow-2xl backdrop-blur-xl">
              <WorkflowProgress tripId={createdTripId} />
            </div>
          ) : (
            <>
              <div ref={headerRef} className="mx-auto max-w-2xl space-y-2 text-center sm:text-left">
                <div className="plan-stagger flex flex-wrap items-center justify-center gap-2 text-xs font-semibold uppercase tracking-widest text-emerald-400 sm:justify-start">
                  <MapPin className="h-3.5 w-3.5" />
                  <span>
                    {originCity.name}, {originCity.state}
                  </span>
                  <ArrowRight className="h-3.5 w-3.5" />
                  <span>
                    {destCity.name}, {destCity.state}
                  </span>
                </div>
                <h1 className="plan-stagger font-display text-3xl font-semibold tracking-tight text-white sm:text-4xl">
                  {t.planYourTrip}: {originCity.name} to {destCity.name}
                </h1>
                <p className="plan-stagger text-sm text-white/80">
                  {t.planSubtitle}
                </p>
              </div>

              <TripWizard
                initialOrigin={initialOrigin}
                initialDestination={initialDestination}
                isSubmitting={mutation.isPending}
                submitError={mutation.error ? mutation.error.message : null}
                onSubmit={(payload) => mutation.mutate(payload)}
                onCitiesChange={handleCitiesChange}
              />
            </>
          )}
        </div>
      </div>
    </div>
  );
}
