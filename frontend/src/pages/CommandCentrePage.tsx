import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  Calendar,
  CalendarDays,
  CheckCircle2,
  Compass,
  Download,
  MessageSquare,
  Plane,
  Users,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link, NavLink, useNavigate, useParams } from "react-router-dom";
import { getTripProgress } from "../api/platform";
import {
  getTrip,
  getTripItinerary,
  searchIndiaFlights,
  searchTripHotels,
  searchTripRestaurants,
  searchTripTransport,
} from "../api/trips";
import { Button } from "../components/ui/Button";
import { EmptyState, ErrorState, LoadingState } from "../components/ui/StatusStates";
import { AssistantPanel } from "../features/assistant/components/AssistantPanel";
import { useChitragupt } from "../features/chitragupt/ChitraguptProvider";
import { CityVfxStage } from "../features/destinations/components/CityVfxStage";
import { CITIES } from "../features/destinations/data/cities";
import { loadCityHeroImage } from "../features/destinations/data/cityScenes";
import { ActiveTripReplanPanel } from "../features/itinerary/components/ActiveTripReplanPanel";
import { AttractionDetailPanel } from "../features/itinerary/components/AttractionDetailPanel";
import { DailyItineraryPanel } from "../features/itinerary/components/DailyItineraryPanel";
import { DecisionIntelligencePanel } from "../features/itinerary/components/DecisionIntelligencePanel";
import { ItineraryMap } from "../features/itinerary/components/ItineraryMap";
import { MobilityAndBookingDock } from "../features/itinerary/components/MobilityAndBookingDock";

const TERMINAL_STATES = new Set([
  "awaiting_review",
  "completed",
  "rejected",
  "failed",
  "no_attractions",
]);

export type TripSection = "itinerary" | "mobility" | "routes" | "assistant";

export function CommandCentrePage({ section = "itinerary" }: { section?: TripSection }) {
  const { tripId = "" } = useParams<{ tripId: string }>();
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [liveNotice, setLiveNotice] = useState<{ text: string; tone: "info" | "warn" | "ok" } | null>(null);

  // Real-time SSE updates for trip replanning, progress & new itinerary versions
  useEffect(() => {
    if (!tripId || typeof EventSource === "undefined") return;
    const base = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";
    const es = new EventSource(`${base}/api/trips/${tripId}/events`);
    const invalidate = () => {
      void queryClient.invalidateQueries({ queryKey: ["trip", tripId] });
      void queryClient.invalidateQueries({ queryKey: ["trip-itinerary", tripId] });
      void queryClient.invalidateQueries({ queryKey: ["trip-progress", tripId] });
    };
    const show = (text: string, tone: "info" | "warn" | "ok" = "info") => {
      setLiveNotice({ text, tone });
      invalidate();
    };
    es.addEventListener("trip_planning_started", () => show("Planning your trip...", "info"));
    es.addEventListener("destination_search_completed", () => show("Found places for your trip.", "info"));
    es.addEventListener("itinerary_generation_progress", () => show("Organizing your daily schedule...", "info"));
    es.addEventListener("replanning_started", () => show("Preparing your updated plan...", "info"));
    es.addEventListener("approval_required", () => show("Updated plan ready — review and confirm before applying.", "warn"));
    es.addEventListener("booking_conflict_detected", () => show("A saved booking may be affected. Nothing was changed automatically.", "warn"));
    es.addEventListener("replanning_completed", () => show("Your updated plan has been saved.", "ok"));
    es.addEventListener("itinerary_version_updated", () => show("Itinerary updated.", "ok"));
    es.addEventListener("progress_updated", invalidate);
    return () => {
      es.close();
    };
  }, [tripId, queryClient]);

  useEffect(() => {
    if (tripId && typeof window !== "undefined") {
      window.localStorage.setItem("tg_last_trip_id", tripId);
    }
  }, [tripId]);
  const [selectedDay, setSelectedDay] = useState(1);
  const [selectedPlaceId, setSelectedPlaceId] = useState<string | null>(null);
  const [originHero, setOriginHero] = useState<string | null>(null);
  const [destHero, setDestHero] = useState<string | null>(null);
  const { activeDayCommand, activePlaceCommand, reportScreenState } = useChitragupt();

  // Live voice/text sync from Chitragupt to Day-by-Day Itinerary & Map Pin
  useEffect(() => {
    if (!activeDayCommand) return;
    setSelectedDay(activeDayCommand.day);
  }, [activeDayCommand]);

  useEffect(() => {
    if (!activePlaceCommand) return;
    if (activePlaceCommand.day != null) {
      setSelectedDay(activePlaceCommand.day);
    }
    setSelectedPlaceId(activePlaceCommand.placeId);
  }, [activePlaceCommand]);

  const tripQuery = useQuery({
    queryKey: ["trip", tripId],
    queryFn: () => getTrip(tripId),
    enabled: Boolean(tripId),
    refetchInterval: (query) => {
      if (query.state.error) return false;
      const st = query.state.data?.workflow?.workflow_status;
      return st && TERMINAL_STATES.has(st) ? false : 1000;
    },
  });

  const itineraryQuery = useQuery({
    queryKey: ["trip-itinerary", tripId],
    queryFn: () => getTripItinerary(tripId),
    enabled: Boolean(tripId),
    refetchInterval: () => {
      const st = tripQuery.data?.workflow?.workflow_status;
      return st && TERMINAL_STATES.has(st) ? false : 1500;
    },
  });

  const progressQuery = useQuery({
    queryKey: ["trip-progress", tripId],
    queryFn: () => getTripProgress(tripId),
    enabled: Boolean(tripId),
  });

  const progressMap = useMemo(() => {
    const map: Record<string, { status?: string; is_pinned?: boolean }> = {};
    for (const d of progressQuery.data?.days ?? []) {
      for (const a of d.activities ?? []) {
        map[a.place_id] = { status: a.status, is_pinned: a.is_pinned };
      }
    }
    return map;
  }, [progressQuery.data]);

  const trip = tripQuery.data;

  // Report live trip workspace snapshot to Chitragupt (PII-free)
  useEffect(() => {
    reportScreenState({
      page: section,
      active_trip_id: tripId || null,
      origin: trip?.origin ?? null,
      destination: trip?.destination ?? null,
      selected_day: selectedDay,
      selected_place_id: selectedPlaceId,
      travellers: trip?.travellers ?? null,
    });
  }, [reportScreenState, section, selectedDay, selectedPlaceId, trip?.destination, trip?.origin, trip?.travellers, tripId]);

  // Automatically hydrate itinerary immediately when workflow finishes without requiring manual refresh
  useEffect(() => {
    const st = trip?.workflow?.workflow_status;
    if (st === "awaiting_review" || st === "completed") {
      void itineraryQuery.refetch();
    }
  }, [trip?.workflow?.workflow_status]);

  const transportQuery = useQuery({
    queryKey: ["trip-transport", tripId],
    queryFn: () => searchTripTransport(tripId, ["flight", "train", "bus"]),
    enabled: Boolean(tripId && trip && trip.origin),
    staleTime: 5 * 60 * 1000,
  });

  const hotelCapInr = Math.round(Number(trip?.budget ?? 0) * 0.35);
  const hotelsQuery = useQuery({
    queryKey: ["trip-hotels", tripId, hotelCapInr],
    queryFn: () => searchTripHotels(tripId, hotelCapInr),
    enabled: Boolean(tripId && trip),
    staleTime: 5 * 60 * 1000,
  });

  const restaurantsQuery = useQuery({
    queryKey: ["trip-restaurants", tripId],
    queryFn: () => searchTripRestaurants(tripId, false),
    enabled: Boolean(tripId && trip),
    staleTime: 5 * 60 * 1000,
  });

  useQuery({
    queryKey: ["india-flights-outbound", trip?.trip_id, trip?.origin, trip?.destination, trip?.departure_date],
    queryFn: () =>
      searchIndiaFlights(trip!.origin || trip!.destination, trip!.destination, trip!.departure_date, trip!.travellers),
    enabled: Boolean(tripId && trip && trip.origin),
    staleTime: 5 * 60 * 1000,
  });

  useQuery({
    queryKey: ["india-flights-return", trip?.trip_id, trip?.destination, trip?.origin, trip?.return_date],
    queryFn: () =>
      searchIndiaFlights(trip!.destination, trip!.origin || trip!.destination, trip!.return_date, trip!.travellers),
    enabled: Boolean(tripId && trip && trip.origin),
    staleTime: 5 * 60 * 1000,
  });

  const originCity = useMemo(
    () =>
      CITIES.find((c) => c.name.toLowerCase() === (trip?.origin ?? "Pune").toLowerCase()) ??
      CITIES[0]!,
    [trip?.origin]
  );
  const destCity = useMemo(
    () =>
      CITIES.find((c) => c.name.toLowerCase() === (trip?.destination ?? "Hyderabad").toLowerCase()) ??
      CITIES[1]!,
    [trip?.destination]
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

  if (tripQuery.isLoading) {
    return (
      <div className="tg-glass-scope tg-theme-page min-h-[calc(100vh-4rem)] bg-stone-950 p-8 text-ink">
        <LoadingState message="Loading Travel Command Centre..." />
      </div>
    );
  }

  if (tripQuery.error) {
    const isUnauth = tripQuery.error.message.toLowerCase().includes("unauthorized");
    return (
      <div className="tg-glass-scope tg-theme-page min-h-[calc(100vh-4rem)] bg-stone-950 p-8 text-ink">
        <div className="mx-auto max-w-xl space-y-4">
          <ErrorState
            title="Unable to load trip"
            message={
              isUnauth
                ? "Your browser session does not have the access token for this trip. Please create or launch a new trip from Plan & Launch."
                : tripQuery.error.message
            }
          />
          <Link to="/plan" className="inline-block">
            <Button variant="primary" size="sm">
              Go to Plan & Launch
            </Button>
          </Link>
        </div>
      </div>
    );
  }

  if (!trip) {
    return (
      <div className="tg-glass-scope tg-theme-page min-h-[calc(100vh-4rem)] bg-stone-950 p-8 text-ink">
        <EmptyState title="Trip not found" description="No trip data was returned." />
      </div>
    );
  }

  const proposal = itineraryQuery.data?.proposal ?? null;
  const proposalExtras = (proposal ?? {}) as {
    destinations?: Array<{
      sequence_order?: number;
      destination_name: string;
      stay_days: number;
      latitude?: number;
      longitude?: number;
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
  };
  const visits = proposal?.visits ?? [];

  // Dynamically sync selected stop whenever the user switches Day in Day-by-Day Itinerary
  const handleSelectDay = (day: number) => {
    setSelectedDay(day);
    const firstOnDay = visits.find((v) => v.day === day);
    setSelectedPlaceId(firstOnDay ? firstOnDay.place_id : null);
  };

  const dayVisits = visits.filter((v) => v.day === selectedDay);
  const selectedVisit =
    dayVisits.find((v) => v.place_id === selectedPlaceId) ?? dayVisits[0];

  let fallbackDayPlace: { day: number; name: string; destination?: string } | null = null;
  if (!selectedVisit && typeof window !== "undefined") {
    try {
      const raw = window.localStorage.getItem("tg_day_places");
      const parsed = raw ? (JSON.parse(raw) as Record<string, string[]>) : {};
      const list = parsed[String(selectedDay)] ?? [];
      if (list.length > 0) {
        fallbackDayPlace = { day: selectedDay, name: list[0]!, destination: trip.destination };
      }
    } catch {
      fallbackDayPlace = null;
    }
  }

  const totalDays = Math.max(
    1,
    Math.round(
      (new Date(trip.return_date).getTime() - new Date(trip.departure_date).getTime()) /
        (1000 * 60 * 60 * 24)
    ) + 1
  );

  const sectionTabs: Array<{
    id: TripSection;
    to: string;
    label: string;
    icon: typeof CalendarDays;
  }> = [
    {
      id: "itinerary",
      to: `/trips/${tripId}/itinerary`,
      label: "Day-by-Day Itinerary",
      icon: CalendarDays,
    },
    {
      id: "mobility",
      to: `/trips/${tripId}/mobility`,
      label: "Travel Mobility, Hotels & Ola",
      icon: Plane,
    },
    {
      id: "routes",
      to: `/trips/${tripId}/routes`,
      label: "Route Planner & Insights",
      icon: Compass,
    },
    {
      id: "assistant",
      to: `/trips/${tripId}/assistant`,
      label: "AI Assistant & History",
      icon: MessageSquare,
    },
  ];

  return (
    <div className="tg-glass-scope tg-theme-page relative isolate min-h-[calc(100vh-4rem)] w-full overflow-x-hidden bg-stone-950 text-ink">
      {/* Edge-to-edge split-screen VFX city backdrop matching Discover OS & Plan */}
      <div className="pointer-events-none fixed inset-0 top-14 z-0 grid w-full grid-cols-1 opacity-90 md:grid-cols-2">
        <div className="relative h-full w-full">
          <CityVfxStage
            city={originCity}
            role="Origin"
            fallbackHero={originHero}
            paired={false}
          />
        </div>
        <div className="relative hidden h-full w-full border-l border-white/10 md:block">
          <CityVfxStage
            city={destCity}
            role="Destination"
            fallbackHero={destHero}
            paired={false}
          />
        </div>
      </div>

      <div className="relative z-10 mx-auto max-w-7xl space-y-6 px-4 py-7 sm:px-6 lg:px-8">
        {/* Trip Summary Header + 4-Page Workspace Navigation */}
        <div className="tg-glass-card space-y-4 rounded-2xl border border-white/60 bg-white/20 p-6 text-slate-950 ring-1 ring-slate-950/15 shadow-[inset_0_1px_0_rgba(255,255,255,0.75),inset_0_-1px_0_rgba(15,23,42,0.08),0_10px_32px_rgba(15,23,42,0.18)] backdrop-blur-md">
          <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
            <div className="space-y-1.5">
              <h1 className="font-display text-2xl font-bold text-ink sm:text-3xl">
                {trip.origin ? `${trip.origin} → ${trip.destination}` : `Explore ${trip.destination}`}
              </h1>
              <div className="flex flex-wrap items-center gap-4 text-sm text-ink-muted">
                <span className="inline-flex items-center gap-1.5">
                  <Calendar className="h-4 w-4 text-accent" />
                  {trip.departure_date} to {trip.return_date} ({totalDays} days)
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <Users className="h-4 w-4 text-accent" />
                  {trip.travellers} travellers
                </span>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2.5">
              <Button
                variant="secondary"
                size="sm"
                onClick={() => {
                  const order: TripSection[] = ["itinerary", "mobility", "routes", "assistant"];
                  const idx = order.indexOf(section);
                  if (idx > 0) {
                    navigate(`/trips/${tripId}/${order[idx - 1]}`);
                  } else if (trip.origin) {
                    navigate(
                      `/plan?origin=${encodeURIComponent(trip.origin)}&destination=${encodeURIComponent(trip.destination)}`
                    );
                  } else {
                    navigate(`/plan?mode=within_city&destination=${encodeURIComponent(trip.destination)}`);
                  }
                }}
              >
                <ArrowLeft className="h-4 w-4" />
                Back
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => {
                  const blob = new Blob(
                    [JSON.stringify({ trip, proposal }, null, 2)],
                    { type: "application/json" }
                  );
                  const url = URL.createObjectURL(blob);
                  const a = document.createElement("a");
                  a.href = url;
                  a.download = `itinerary-${(trip.origin || "explore").toLowerCase()}-${trip.destination.toLowerCase()}.json`;
                  a.click();
                  URL.revokeObjectURL(url);
                }}
              >
                <Download className="h-4 w-4" />
                Download
              </Button>
              <Link to={`/trips/${tripId}/approvals`}>
                <Button variant="primary" size="sm">
                  <CheckCircle2 className="h-4 w-4" />
                  Approve & Finalize
                </Button>
              </Link>
            </div>
          </div>

          {/* 4 Separate Pages Navigation Bar */}
          <nav
            aria-label="Trip workspace pages"
            className="flex flex-wrap gap-2 border-t border-border pt-4"
          >
            {sectionTabs.map((tab) => {
              const Icon = tab.icon;
              const isActive = section === tab.id;
              return (
                <NavLink
                  key={tab.id}
                  to={tab.to}
                  className={`inline-flex items-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold transition-all ${
                    isActive
                      ? "bg-accent text-white shadow-md"
                      : "border border-border bg-surface-muted/70 text-ink hover:border-accent/60 hover:text-accent"
                  }`}
                >
                  <Icon className="h-4 w-4" />
                  {tab.label}
                </NavLink>
              );
            })}
          </nav>

          {liveNotice && (
            <div
              role="status"
              className={`flex items-center justify-between gap-2 rounded-xl border px-3.5 py-2 text-xs font-semibold ${
                liveNotice.tone === "warn"
                  ? "border-amber-500/45 bg-amber-500/15 text-amber-950"
                  : liveNotice.tone === "ok"
                  ? "border-emerald-600/40 bg-emerald-500/15 text-emerald-950"
                  : "border-white/60 bg-white/30 text-slate-950"
              }`}
            >
              <span>{liveNotice.text}</span>
              <button
                type="button"
                onClick={() => setLiveNotice(null)}
                className="rounded px-1.5 py-0.5 text-[11px] font-bold hover:bg-white/40"
              >
                Dismiss
              </button>
            </div>
          )}
        </div>

        {/* PAGE 1: Travel Mobility, Flights, Railways, Hotels & Ola Cabs */}
        {section === "mobility" && (
          <MobilityAndBookingDock
            trip={trip}
            proposal={proposal}
            transportOptions={transportQuery.data?.ranked_options}
            hotels={hotelsQuery.data}
            restaurants={restaurantsQuery.data}
            isFetchingTransport={transportQuery.isFetching}
            isFetchingHotels={hotelsQuery.isFetching}
            isFetchingRestaurants={restaurantsQuery.isFetching}
            onRefreshTransport={() => void transportQuery.refetch()}
            onRefreshHotels={() => void hotelsQuery.refetch()}
            onRefreshRestaurants={() => void restaurantsQuery.refetch()}
          />
        )}

        {/* PAGE 2: Day-by-Day Itinerary + Trip Progress & Live Replanning + Map */}
        {section === "itinerary" && (
          visits.length === 0 ? (
            <EmptyState
              title="Itinerary not ready yet"
              description={`Current status: ${trip.workflow.workflow_status}.`}
            />
          ) : (
            <>
              <ActiveTripReplanPanel tripId={tripId} selectedDay={selectedDay} />

              <DailyItineraryPanel
                visits={visits}
                routes={proposal?.routes}
                totalDays={totalDays}
                selectedDay={selectedDay}
                onSelectDay={handleSelectDay}
                selectedPlaceId={selectedVisit?.place_id ?? null}
                onSelectPlace={setSelectedPlaceId}
                destinations={proposalExtras.destinations}
              />

              <div className="grid gap-6 lg:grid-cols-12">
                <div className="lg:col-span-7">
                  <ItineraryMap
                    visits={visits}
                    selectedPlaceId={selectedVisit?.place_id ?? null}
                    onSelectPlace={setSelectedPlaceId}
                    hotel={proposal?.hotel}
                    destinations={proposalExtras.destinations}
                    progressMap={progressMap}
                    selectedDay={selectedDay}
                  />
                </div>

                <div className="lg:col-span-5">
                  <AttractionDetailPanel
                    visit={selectedVisit}
                    fallbackDayPlace={fallbackDayPlace}
                  />
                </div>
              </div>
            </>
          )
        )}

        {/* PAGE 3: Smart Trip Insights & Route Planner */}
        {section === "routes" && (
          <DecisionIntelligencePanel
            proposal={proposal}
            restaurants={restaurantsQuery.data ?? []}
            origin={trip.origin || trip.destination}
            destination={trip.destination}
            onSelectPlace={setSelectedPlaceId}
          />
        )}

        {/* PAGE 4: AI Assistant & History */}
        {section === "assistant" && (
          <AssistantPanel
            trip={trip}
            proposal={proposal}
            onSelectDay={setSelectedDay}
            onSelectPlace={setSelectedPlaceId}
          />
        )}
      </div>
    </div>
  );
}
