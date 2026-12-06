import { useQuery } from "@tanstack/react-query";
import { Calendar, CheckCircle2, Download, MessageSquare, Users } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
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
import { CityVfxStage } from "../features/destinations/components/CityVfxStage";
import { CITIES } from "../features/destinations/data/cities";
import { loadCityHeroImage } from "../features/destinations/data/cityScenes";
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

export function CommandCentrePage() {
  const { tripId = "" } = useParams<{ tripId: string }>();
  const [selectedDay, setSelectedDay] = useState(1);
  const [selectedPlaceId, setSelectedPlaceId] = useState<string | null>(null);
  const [originHero, setOriginHero] = useState<string | null>(null);
  const [destHero, setDestHero] = useState<string | null>(null);

  const tripQuery = useQuery({
    queryKey: ["trip", tripId],
    queryFn: () => getTrip(tripId),
    enabled: Boolean(tripId),
    refetchInterval: (query) => {
      if (query.state.error) return false;
      const st = query.state.data?.workflow?.workflow_status;
      return st && TERMINAL_STATES.has(st) ? false : 2500;
    },
  });

  const itineraryQuery = useQuery({
    queryKey: ["trip-itinerary", tripId],
    queryFn: () => getTripItinerary(tripId),
    enabled: Boolean(tripId),
  });

  const trip = tripQuery.data;

  const transportQuery = useQuery({
    queryKey: ["trip-transport", tripId],
    queryFn: () => searchTripTransport(tripId, ["flight", "train", "bus"]),
    enabled: Boolean(tripId && trip),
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

  const outboundFlightsQuery = useQuery({
    queryKey: ["india-flights-outbound", trip?.trip_id, trip?.origin, trip?.destination, trip?.departure_date],
    queryFn: () =>
      searchIndiaFlights(trip!.origin, trip!.destination, trip!.departure_date, trip!.travellers),
    enabled: Boolean(tripId && trip),
    staleTime: 5 * 60 * 1000,
  });

  const returnFlightsQuery = useQuery({
    queryKey: ["india-flights-return", trip?.trip_id, trip?.destination, trip?.origin, trip?.return_date],
    queryFn: () =>
      searchIndiaFlights(trip!.destination, trip!.origin, trip!.return_date, trip!.travellers),
    enabled: Boolean(tripId && trip),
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
      <div className="min-h-[calc(100vh-4rem)] bg-stone-950 p-8 text-white">
        <LoadingState message="Loading Travel Command Centre..." />
      </div>
    );
  }

  if (tripQuery.error) {
    const isUnauth = tripQuery.error.message.toLowerCase().includes("unauthorized");
    return (
      <div className="tg-theme-page min-h-[calc(100vh-4rem)] bg-stone-950 p-8 text-white">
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
      <div className="min-h-[calc(100vh-4rem)] bg-stone-950 p-8 text-white">
        <EmptyState title="Trip not found" description="No trip data was returned." />
      </div>
    );
  }

  const proposal = itineraryQuery.data?.proposal ?? null;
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

  return (
    <div className="tg-glass-scope relative isolate min-h-[calc(100vh-4rem)] w-full overflow-x-hidden bg-stone-950">
      {/* Edge-to-edge split-screen VFX city backdrop matching Discover OS & Plan */}
      <div className="pointer-events-none fixed inset-0 top-16 z-0 grid w-full grid-cols-1 opacity-45 md:grid-cols-2">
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
      <div className="flex flex-col gap-4 rounded-2xl border border-white/15 bg-stone-950/85 p-5 text-white shadow-2xl backdrop-blur-xl lg:flex-row lg:items-center lg:justify-between">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="font-display text-2xl font-semibold text-white">
              {trip.origin} → {trip.destination}
            </h1>
          </div>
          <div className="flex flex-wrap items-center gap-4 text-xs text-white/75">
            <span className="inline-flex items-center gap-1">
              <Calendar className="h-3.5 w-3.5 text-emerald-400" />
              {trip.departure_date} to {trip.return_date} ({totalDays} days)
            </span>
            <span className="inline-flex items-center gap-1">
              <Users className="h-3.5 w-3.5 text-emerald-400" />
              {trip.travellers} travellers
            </span>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="secondary"
            size="sm"
            onClick={() =>
              document.getElementById("travel-assistant-section")?.scrollIntoView({ behavior: "smooth" })
            }
          >
            <MessageSquare className="h-4 w-4" />
            AI Assistant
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
              a.download = `itinerary-${trip.origin.toLowerCase()}-${trip.destination.toLowerCase()}.json`;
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

      {visits.length === 0 ? (
        <EmptyState
          title="Itinerary not ready yet"
          description={`Current workflow status: ${trip.workflow.workflow_status}.`}
        />
      ) : (
        <>
          <DailyItineraryPanel
            visits={visits}
            routes={proposal?.routes}
            totalDays={totalDays}
            selectedDay={selectedDay}
            onSelectDay={handleSelectDay}
            selectedPlaceId={selectedVisit?.place_id ?? null}
            onSelectPlace={setSelectedPlaceId}
          />

          <div className="grid gap-6 lg:grid-cols-12">
            <div className="lg:col-span-7">
              <ItineraryMap
                visits={visits}
                selectedPlaceId={selectedVisit?.place_id ?? null}
                onSelectPlace={setSelectedPlaceId}
                hotel={proposal?.hotel}
              />
            </div>

            <div className="lg:col-span-5">
              <AttractionDetailPanel
                visit={selectedVisit}
                fallbackDayPlace={fallbackDayPlace}
              />
            </div>
          </div>

          <DecisionIntelligencePanel
            proposal={proposal}
            hotels={hotelsQuery.data ?? []}
            outboundFlights={outboundFlightsQuery.data?.flights ?? []}
            returnFlights={returnFlightsQuery.data?.flights ?? []}
            restaurants={restaurantsQuery.data ?? []}
            origin={trip.origin}
            destination={trip.destination}
            onSelectPlace={setSelectedPlaceId}
          />
        </>
      )}

      <AssistantPanel
        trip={trip}
        proposal={proposal}
        onSelectDay={setSelectedDay}
        onSelectPlace={setSelectedPlaceId}
      />
      </div>
    </div>
  );
}
