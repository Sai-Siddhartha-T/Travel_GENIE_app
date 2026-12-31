import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import {
  Bus,
  Car,
  Check,
  Download,
  Hotel,
  Plane,
  Plus,
  Sparkles,
  Star,
  Train,
  Trash2,
  Utensils,
  Wallet,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import {
  getCatalogFood,
  getCatalogHotels,
  getCatalogTravelModes,
  searchIndiaFlights,
} from "../../../api/trips";
import { Button } from "../../../components/ui/Button";
import { ErrorState } from "../../../components/ui/StatusStates";
import { useI18n } from "../../../i18n/translations";
import type { TravelMode, TripCreateRequest } from "../../../types/api";
import { useChitragupt } from "../../chitragupt/ChitraguptProvider";
import { resolveFrontendCity } from "../../chitragupt/screenState";
import type { ChitraguptPlanDraft } from "../../chitragupt/types";
import { CITIES, TRAVEL_CATEGORIES } from "../../destinations/data/cities";
import { CITY_FAMOUS_PLACES } from "../../destinations/data/cityAttractions";

type IntercityMode = "FLIGHT" | "RAIL" | "BUS" | "DRIVE";

const INTERCITY_MODES: { value: IntercityMode; label: string; routeMode: TravelMode }[] = [
  { value: "FLIGHT", label: "Flight (Live Search)", routeMode: "DRIVE" },
  { value: "RAIL", label: "Railways (Trains)", routeMode: "DRIVE" },
  { value: "BUS", label: "Intercity Bus (AC Sleeper / Volvo)", routeMode: "DRIVE" },
  { value: "DRIVE", label: "Car / Cab (Outstation / Drive)", routeMode: "DRIVE" },
];

interface BudgetHotelTemplate {
  id: string;
  nameSuffix: string;
  tier: string;
  nightlyInr: number;
  rating: number;
  imageIndex: number;
}

const HOTEL_TEMPLATES: BudgetHotelTemplate[] = [
  { id: "budget-inn", nameSuffix: "Central Residency", tier: "Value Stay", nightlyInr: 1800, rating: 4.3, imageIndex: 1 },
  { id: "boutique", nameSuffix: "Heritage Boutique Hotel", tier: "Mid-Range", nightlyInr: 3200, rating: 4.6, imageIndex: 2 },
  { id: "grand", nameSuffix: "Grand Palace Resort", tier: "Premium", nightlyInr: 5800, rating: 4.8, imageIndex: 3 },
];

interface TransportCardOption {
  id: string;
  title: string;
  subtitle: string;
  duration: string;
  priceInr: number;
  imageUrl: string;
  mode: IntercityMode;
}

interface FoodCafeOption {
  id: string;
  name: string;
  cuisine: string;
  rating: number;
  dailyPriceInr: number;
  imageUrl: string;
}

interface TripWizardProps {
  initialOrigin: string;
  initialDestination: string;
  externalDraft?: ChitraguptPlanDraft | null;
  autoFillNonce?: number;
  downloadNonce?: number;
  isSubmitting: boolean;
  submitError: string | null;
  onSubmit: (payload: TripCreateRequest) => void;
  onCitiesChange?: (originName: string, destinationName: string) => void;
}

export function TripWizard({
  initialOrigin,
  initialDestination,
  externalDraft,
  autoFillNonce = 0,
  downloadNonce = 0,
  isSubmitting,
  submitError,
  onSubmit,
  onCitiesChange,
}: TripWizardProps) {
  const { t } = useI18n();
  const steps = [
    t.stepCities,
    t.stepDates,
    t.stepTravellers,
    t.stepBudget,
    t.stepPlaces,
    t.stepReview,
  ];

  const [step, setStep] = useState(0);
  const [origin, setOrigin] = useState(initialOrigin || "Pune");
  const [destination, setDestination] = useState(initialDestination || "Hyderabad");
  const [departureDate, setDepartureDate] = useState("");
  const [returnDate, setReturnDate] = useState("");
  const [travellers, setTravellers] = useState(2);

  // Separate area budgets (Total Budget auto-calculated at top)
  const [travelBudget, setTravelBudget] = useState(12000);
  const [hotelBudget, setHotelBudget] = useState(10000);
  const [foodBudget, setFoodBudget] = useState(5000);
  const [miscBudget, setMiscBudget] = useState(3000);
  const totalBudget =
    Math.max(0, Number(travelBudget) || 0) +
    Math.max(0, Number(hotelBudget) || 0) +
    Math.max(0, Number(foodBudget) || 0) +
    Math.max(0, Number(miscBudget) || 0);

  const [intercityMode, setIntercityMode] = useState<IntercityMode>("FLIGHT");
  const [selectedTransportId, setSelectedTransportId] = useState<string>("rail-1");
  const [interests, setInterests] = useState<string[]>(["Heritage", "Culture"]);
  const [selectedHotelId, setSelectedHotelId] = useState<string | null>("budget-inn");
  const [selectedFoodIds, setSelectedFoodIds] = useState<string[]>(["food-1", "food-2"]);
  const [dayPlaces, setDayPlaces] = useState<Record<number, string[]>>({ 1: [] });
  const [placeDrafts, setPlaceDrafts] = useState<Record<number, string>>({});
  const [validationError, setValidationError] = useState<string | null>(null);
  const { reportScreenState, lastUIControlEvent } = useChitragupt();

  // Sync origin/destination whenever parent URL or props change after mount
  useEffect(() => {
    if (initialOrigin) {
      const mo = resolveFrontendCity(CITIES, initialOrigin);
      setOrigin(mo?.name ?? initialOrigin);
    }
  }, [initialOrigin]);

  useEffect(() => {
    if (initialDestination) {
      const md = resolveFrontendCity(CITIES, initialDestination);
      setDestination(md?.name ?? initialDestination);
    }
  }, [initialDestination]);

  useEffect(() => {
    onCitiesChange?.(origin, destination);
  }, [origin, destination, onCitiesChange]);

  // Live synchronization when Chitragupt autonomously fills Plan & Launch steps
  useEffect(() => {
    if (!externalDraft) return;
    if (externalDraft.origin) {
      const mo = resolveFrontendCity(CITIES, externalDraft.origin);
      setOrigin(mo?.name ?? externalDraft.origin);
    }
    if (externalDraft.destination) {
      const md = resolveFrontendCity(CITIES, externalDraft.destination);
      setDestination(md?.name ?? externalDraft.destination);
    }
    if (externalDraft.departure_date) setDepartureDate(externalDraft.departure_date);
    if (externalDraft.return_date) setReturnDate(externalDraft.return_date);
    if (externalDraft.travellers != null) setTravellers(externalDraft.travellers);
    if (externalDraft.travel_budget != null) setTravelBudget(externalDraft.travel_budget);
    if (externalDraft.hotel_budget != null) setHotelBudget(externalDraft.hotel_budget);
    if (externalDraft.food_budget != null) setFoodBudget(externalDraft.food_budget);
    if (externalDraft.misc_budget != null) setMiscBudget(externalDraft.misc_budget);
    if (externalDraft.intercity_mode) setIntercityMode(externalDraft.intercity_mode);
    if (externalDraft.interests?.length) setInterests(externalDraft.interests);
    if (externalDraft.selected_transport?.id) {
      setSelectedTransportId(String(externalDraft.selected_transport.id));
    }
    if (externalDraft.selected_hotel?.id) {
      setSelectedHotelId(String(externalDraft.selected_hotel.id));
    }
    if (externalDraft.selected_food_ids?.length) {
      setSelectedFoodIds(externalDraft.selected_food_ids);
    }
    if (externalDraft.day_places && Object.keys(externalDraft.day_places).length > 0) {
      const mapped: Record<number, string[]> = {};
      for (const [k, v] of Object.entries(externalDraft.day_places)) {
        mapped[Number(k)] = Array.isArray(v) ? v : [];
      }
      setDayPlaces(mapped);
    }
    if (externalDraft.step != null) {
      setStep(Math.max(0, Math.min(steps.length - 1, externalDraft.step)));
    }
    setValidationError(null);
  }, [externalDraft]);

  const originCity = useMemo(
    () =>
      CITIES.find((c) => c.name.toLowerCase() === origin.toLowerCase()) ??
      CITIES[0]!,
    [origin]
  );

  const destCity = useMemo(
    () =>
      CITIES.find((c) => c.name.toLowerCase() === destination.toLowerCase()) ??
      CITIES[1]!,
    [destination]
  );

  const cityTailoredInterests = useMemo(() => {
    const combined = new Set<string>([
      ...TRAVEL_CATEGORIES,
      ...destCity.categories,
      ...destCity.keywords.slice(0, 4).map((k) => k.charAt(0).toUpperCase() + k.slice(1)),
    ]);
    return Array.from(combined);
  }, [destCity]);

  const durationDays =
    departureDate && returnDate && returnDate > departureDate
      ? Math.round(
          (new Date(returnDate).getTime() - new Date(departureDate).getTime()) /
            (1000 * 60 * 60 * 24)
        ) + 1
      : 0;
  const activeDays = Math.max(1, durationDays || 3);
  const nights = Math.max(1, durationDays > 0 ? durationDays - 1 : 2);

  // Live SerpApi flights + 20-city PostgreSQL Catalog (Flights, Railways, Buses, Hotels, Food/Cafes)
  const queryFlightDate = departureDate || "2027-01-15";
  const flightsQuery = useQuery({
    queryKey: ["wizard-flights", origin, destination, queryFlightDate, travellers],
    queryFn: () => searchIndiaFlights(origin, destination, queryFlightDate, travellers),
    enabled: step === 3 && intercityMode === "FLIGHT" && Boolean(origin && destination),
    staleTime: 5 * 60 * 1000,
  });

  const catalogTravelQuery = useQuery({
    queryKey: ["catalog-travel", origin, destination, intercityMode],
    queryFn: () =>
      getCatalogTravelModes(
        origin,
        destination,
        intercityMode === "DRIVE" ? undefined : intercityMode
      ),
    enabled: Boolean(origin && destination && intercityMode !== "DRIVE"),
    staleTime: 5 * 60 * 1000,
  });

  const catalogHotelsQuery = useQuery({
    queryKey: ["catalog-hotels", destCity.name],
    queryFn: () => getCatalogHotels(destCity.name),
    enabled: Boolean(destCity.name),
    staleTime: 5 * 60 * 1000,
  });

  const catalogFoodQuery = useQuery({
    queryKey: ["catalog-food", destCity.name],
    queryFn: () => getCatalogFood(destCity.name),
    enabled: Boolean(destCity.name),
    staleTime: 5 * 60 * 1000,
  });

  // Transport cards based on selected travel mode & travelBudget (4 price tiers with images)
  const transportCards = useMemo<
    (TransportCardOption & {
      providerName?: string;
      serviceCode?: string;
      tier?: string;
      cabinClass?: string;
      departureTime?: string;
      arrivalTime?: string;
    })[]
  >(() => {
    const destImg = `/cities/${destCity.id}/place-1.webp`;
    const origImg = `/cities/${originCity.id}/place-1.webp`;
    const catalogItems = catalogTravelQuery.data?.items ?? [];
    if (intercityMode !== "DRIVE" && catalogItems.length > 0) {
      return catalogItems.map((item) => ({
        id: item.id,
        title: `${item.provider_name} (${item.service_code})`,
        subtitle: `${item.tier.toUpperCase()} • ${item.cabin_class} • ${item.departure_time} → ${item.arrival_time}`,
        duration: item.duration_label,
        priceInr: item.price_inr * travellers,
        imageUrl: item.image_url,
        mode: item.mode_type,
        providerName: item.provider_name,
        serviceCode: item.service_code,
        tier: item.tier,
        cabinClass: item.cabin_class,
        departureTime: item.departure_time,
        arrivalTime: item.arrival_time,
      }));
    }
    if (intercityMode === "FLIGHT") {
      const live = (flightsQuery.data?.flights ?? []).slice(0, 4).map((f, idx) => ({
        id: f.candidate_id || `flight-${idx}`,
        title: `${f.carrier} (${f.flight_number})`,
        subtitle: `${f.departure_airport} → ${f.arrival_airport} • ${f.stops === 0 ? "Non-stop" : `${f.stops} stop`}`,
        duration: `${f.duration_minutes} min`,
        priceInr: f.fare_paise != null ? Math.round(f.fare_paise / 100) : 4200 * travellers,
        imageUrl: idx % 2 === 0 ? destImg : origImg,
        mode: "FLIGHT" as const,
      }));
      if (live.length > 0) return live;
      return [
        {
          id: "flight-saver",
          title: `IndiGo Saver • ${origin} → ${destination}`,
          subtitle: "Non-stop Morning Flight",
          duration: "1h 25m",
          priceInr: 3600 * travellers,
          imageUrl: destImg,
          mode: "FLIGHT",
        },
        {
          id: "flight-flex",
          title: `Air India Express • ${origin} → ${destination}`,
          subtitle: "Direct Afternoon Flight + Cabin Bag",
          duration: "1h 35m",
          priceInr: 4400 * travellers,
          imageUrl: origImg,
          mode: "FLIGHT",
        },
        {
          id: "flight-prime",
          title: `Vistara / Air India • ${origin} → ${destination}`,
          subtitle: "Evening Flight with Complimentary Meal",
          duration: "1h 30m",
          priceInr: 5600 * travellers,
          imageUrl: `/cities/${destCity.id}/place-2.webp`,
          mode: "FLIGHT",
        },
      ];
    }
    if (intercityMode === "RAIL") {
      return [
        {
          id: "rail-1",
          title: `${origin}–${destination} Superfast Express (SL)`,
          subtitle: "IRCTC Sleeper Class • Reserved Seats",
          duration: "9h 30m",
          priceInr: 650 * travellers,
          imageUrl: origImg,
          mode: "RAIL",
        },
        {
          id: "rail-2",
          title: `${origin}–${destination} Express (3A AC)`,
          subtitle: "IRCTC 3-Tier AC • Bedding Included",
          duration: "9h 15m",
          priceInr: 1450 * travellers,
          imageUrl: destImg,
          mode: "RAIL",
        },
        {
          id: "rail-3",
          title: `${origin}–${destination} Shatabdi / 2A AC`,
          subtitle: "IRCTC 2-Tier AC • Priority Fast Train",
          duration: "8h 10m",
          priceInr: 2250 * travellers,
          imageUrl: `/cities/${destCity.id}/place-2.webp`,
          mode: "RAIL",
        },
      ];
    }
    if (intercityMode === "BUS") {
      return [
        {
          id: "bus-1",
          title: `AC Seater Coach • ${origin} → ${destination}`,
          subtitle: "Overnight Highway Express",
          duration: "10h 30m",
          priceInr: 850 * travellers,
          imageUrl: origImg,
          mode: "BUS",
        },
        {
          id: "bus-2",
          title: `Volvo Multi-Axle Sleeper • ${origin} → ${destination}`,
          subtitle: "Semi-Sleeper / Berth + Charging",
          duration: "9h 45m",
          priceInr: 1350 * travellers,
          imageUrl: destImg,
          mode: "BUS",
        },
      ];
    }
    return [
      {
        id: "drive-1",
        title: `Ola Outstation Sedan • ${origin} → ${destination}`,
        subtitle: "AC Sedan (up to 4 pax) • Door-to-Door",
        duration: "8h 30m",
        priceInr: 5800,
        imageUrl: origImg,
        mode: "DRIVE",
      },
      {
        id: "drive-2",
        title: `Ola Outstation Prime SUV • ${origin} → ${destination}`,
        subtitle: "Innova / Ertiga (up to 6 pax) • Extra Luggage",
        duration: "8h 15m",
        priceInr: 8200,
        imageUrl: destImg,
        mode: "DRIVE",
      },
    ];
  }, [
    intercityMode,
    flightsQuery.data,
    catalogTravelQuery.data,
    origin,
    destination,
    travellers,
    destCity.id,
    originCity.id,
  ]);

  const budgetFittingTransport = useMemo(
    () => transportCards.filter((c) => c.priceInr <= travelBudget),
    [transportCards, travelBudget]
  );

  const selectedTransport =
    budgetFittingTransport.find((c) => c.id === selectedTransportId) ??
    budgetFittingTransport[0] ??
    null;

  // Hotels with images across 4 budget/price tiers from 20-city PostgreSQL catalog
  const allHotels = useMemo(() => {
    const catalogHotels = catalogHotelsQuery.data?.items ?? [];
    if (catalogHotels.length > 0) {
      return catalogHotels.map((h) => ({
        id: h.id,
        name: h.hotel_name,
        tier: `${h.tier.toUpperCase()} • ${h.neighbourhood}`,
        nightlyInr: h.nightly_inr,
        rating: h.star_rating,
        totalStayInr: h.nightly_inr * nights,
        imageUrl: h.image_url,
      }));
    }
    return HOTEL_TEMPLATES.map((tpl) => ({
      ...tpl,
      name: `${destCity.name} ${tpl.nameSuffix}`,
      totalStayInr: tpl.nightlyInr * nights,
      imageUrl: `/cities/${destCity.id}/place-${tpl.imageIndex}.jpg`,
    }));
  }, [catalogHotelsQuery.data, destCity.id, destCity.name, nights]);

  const budgetHotels = useMemo(
    () => allHotels.filter((h) => h.totalStayInr <= hotelBudget),
    [allHotels, hotelBudget]
  );

  const selectedHotel =
    budgetHotels.find((h) => h.id === selectedHotelId) ?? budgetHotels[0] ?? null;

  // Food & Cafes with images, 5-star ratings, review counts & price ranges for all 20 cities
  const perDayFoodBudget = Math.round(foodBudget / activeDays);
  const foodCafeOptions = useMemo<
    (FoodCafeOption & { priceTier?: string; reviewCount?: number })[]
  >(() => {
    const catalogFood = catalogFoodQuery.data?.items ?? [];
    if (catalogFood.length > 0) {
      return catalogFood.map((f) => ({
        id: f.id,
        name: f.name,
        cuisine: `${f.category} • ${f.signature_dish} (${f.neighbourhood})`,
        rating: f.rating,
        reviewCount: f.review_count ?? 850,
        priceTier: (f.price_tier ?? "casual").replace("_", " ").toUpperCase(),
        dailyPriceInr: Math.max(200, Math.round((f.avg_cost_for_two_inr / 2) * travellers)),
        imageUrl: f.image_url,
      }));
    }
    const basePerPerson = 220;
    const cityTag = destCity.name;
    return [
      {
        id: "food-1",
        name: `${cityTag} Heritage Chai & Bakery`,
        cuisine: "Local Breakfast & Street Cafe",
        rating: 4.5,
        dailyPriceInr: Math.round(basePerPerson * travellers * 1.0),
        imageUrl: `/cities/${destCity.id}/place-2.webp`,
      },
      {
        id: "food-2",
        name: `${cityTag} Spice Kitchen & Thali`,
        cuisine: "Authentic Regional Dining",
        rating: 4.6,
        dailyPriceInr: Math.round(350 * travellers),
        imageUrl: `/cities/${destCity.id}/place-3.webp`,
      },
      {
        id: "food-3",
        name: `${cityTag} Courtyard Roastery & Bistro`,
        cuisine: "Specialty Coffee & All-Day Cafe",
        rating: 4.7,
        dailyPriceInr: Math.round(520 * travellers),
        imageUrl: `/cities/${destCity.id}/place-4.webp`,
      },
    ];
  }, [catalogFoodQuery.data, destCity.id, destCity.name, travellers]);

  const budgetFoodOptions = useMemo(
    () => foodCafeOptions.filter((f) => f.dailyPriceInr <= perDayFoodBudget),
    [foodCafeOptions, perDayFoodBudget]
  );

  const toggleFoodSelection = (id: string) => {
    setSelectedFoodIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const validateStep = (targetStep: number): boolean => {
    setValidationError(null);
    if (targetStep === 0) {
      if (!origin || !destination) {
        setValidationError("Please select both an origin and destination city.");
        return false;
      }
      if (origin === destination) {
        setValidationError("Origin and destination must be different.");
        return false;
      }
    }
    if (targetStep === 1) {
      if (!departureDate || !returnDate) {
        setValidationError("Please select both departure and return dates.");
        return false;
      }
      if (returnDate <= departureDate) {
        setValidationError("Return date must be after departure date.");
        return false;
      }
      if (durationDays > 30) {
        setValidationError("Trip duration cannot exceed 30 days.");
        return false;
      }
    }
    if (targetStep === 2) {
      if (!Number.isInteger(travellers) || travellers < 1 || travellers > 50) {
        setValidationError("Travellers must be between 1 and 50.");
        return false;
      }
    }
    if (targetStep === 3) {
      if (!Number.isFinite(totalBudget) || totalBudget <= 0) {
        setValidationError("Total trip budget must be greater than ₹0.");
        return false;
      }
      if (!selectedTransport) {
        const minTransport = Math.min(...transportCards.map((t) => t.priceInr));
        setValidationError(
          `Travel Mode Budget (₹${travelBudget.toLocaleString("en-IN")}) is below the lowest ${intercityMode} option (₹${minTransport.toLocaleString("en-IN")}). Increase Travel Mode Budget or switch travel mode.`
        );
        return false;
      }
      if (!selectedHotel) {
        const minHotel = Math.min(...allHotels.map((h) => h.totalStayInr));
        setValidationError(
          `Staying Hotel Budget (₹${hotelBudget.toLocaleString("en-IN")}) is below the lowest stay option (₹${minHotel.toLocaleString("en-IN")}). Increase Staying Hotel Budget.`
        );
        return false;
      }
    }
    return true;
  };

  const handleNext = () => {
    if (validateStep(step)) {
      setStep((s) => Math.min(steps.length - 1, s + 1));
    }
  };

  const toggleInterest = (cat: string) => {
    setInterests((prev) =>
      prev.includes(cat) ? prev.filter((c) => c !== cat) : [...prev, cat]
    );
  };

  const handleAddPlace = (day: number) => {
    const val = (placeDrafts[day] ?? "").trim();
    if (!val) return;
    setDayPlaces((prev) => ({
      ...prev,
      [day]: [...(prev[day] ?? []), val],
    }));
    setPlaceDrafts((prev) => ({ ...prev, [day]: "" }));
  };

  const handleRemovePlace = (day: number, idx: number) => {
    setDayPlaces((prev) => ({
      ...prev,
      [day]: (prev[day] ?? []).filter((_, i) => i !== idx),
    }));
  };

  const famousPlacesForCity = useMemo(
    () => CITY_FAMOUS_PLACES[destCity.id] ?? destCity.landmarks,
    [destCity]
  );

  const handleAiAutoFillPlaces = () => {
    const totalDays = Math.max(1, durationDays || 3);
    const pool = famousPlacesForCity.length > 0 ? famousPlacesForCity : destCity.landmarks;
    const perDay = Math.max(2, Math.min(3, Math.floor(pool.length / totalDays) || 2));
    const next: Record<number, string[]> = {};
    let cursor = 0;
    for (let day = 1; day <= totalDays; day++) {
      const picks: string[] = [];
      for (let k = 0; k < perDay; k++) {
        const candidate = pool[cursor % pool.length]!;
        if (!picks.includes(candidate)) {
          picks.push(candidate);
        }
        cursor++;
      }
      next[day] = picks;
    }
    setDayPlaces(next);
  };

  useEffect(() => {
    if (autoFillNonce > 0) {
      handleAiAutoFillPlaces();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [autoFillNonce]);

  // Continuously report full live wizard state to Chitragupt (PII-free)
  useEffect(() => {
    reportScreenState({
      page: "plan",
      planning_mode: "city_to_city",
      origin,
      destination,
      wizard_step: step,
      wizard_step_label: steps[step] ?? "",
      visible_dates: {
        departure_date: departureDate || undefined,
        return_date: returnDate || undefined,
      },
      travellers,
      intercity_mode: intercityMode,
      visible_budgets: {
        travel_budget: travelBudget,
        hotel_budget: hotelBudget,
        food_budget: foodBudget,
        misc_budget: miscBudget,
        total_budget: totalBudget,
      },
      selected_option_ids: {
        transport_id: selectedTransport?.id ?? selectedTransportId,
        hotel_id: selectedHotel?.id ?? selectedHotelId,
        food_ids: selectedFoodIds,
      },
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [
    departureDate,
    destination,
    foodBudget,
    hotelBudget,
    intercityMode,
    miscBudget,
    origin,
    reportScreenState,
    returnDate,
    selectedFoodIds,
    selectedHotel?.id,
    selectedHotelId,
    selectedTransport?.id,
    selectedTransportId,
    step,
    totalBudget,
    travelBudget,
    travellers,
  ]);

  // Execute live Chitragupt micro-controls inside TripWizard
  useEffect(() => {
    if (!lastUIControlEvent) return;
    const { action } = lastUIControlEvent;
    const p = action.payload ?? {};
    if (action.type === "patch_screen_form") {
      const fk = String(p.field ?? "");
      const fv = p.value;
      if (fk === "origin") {
        const mo = resolveFrontendCity(CITIES, String(fv));
        if (mo) setOrigin(mo.name);
      } else if (fk === "destination") {
        const md = resolveFrontendCity(CITIES, String(fv));
        if (md) setDestination(md.name);
      } else if (fk === "departure_date") setDepartureDate(String(fv ?? ""));
      else if (fk === "return_date") setReturnDate(String(fv ?? ""));
      else if (fk === "travellers") setTravellers(Math.max(1, Math.min(50, Number(fv) || 1)));
      else if (fk === "travel_budget") setTravelBudget(Math.max(0, Number(fv) || 0));
      else if (fk === "hotel_budget") setHotelBudget(Math.max(0, Number(fv) || 0));
      else if (fk === "food_budget") setFoodBudget(Math.max(0, Number(fv) || 0));
      else if (fk === "misc_budget") setMiscBudget(Math.max(0, Number(fv) || 0));
      else if (fk === "intercity_mode") {
        const m = String(fv).toUpperCase() as IntercityMode;
        if (m === "FLIGHT" || m === "RAIL" || m === "BUS" || m === "DRIVE") setIntercityMode(m);
      } else if (fk === "step") {
        setStep(Math.max(0, Math.min(steps.length - 1, Number(fv) || 0)));
      }
      setValidationError(null);
    } else if (action.type === "select_ui_option") {
      const kind = String(p.option_kind ?? "");
      const val = String(p.value ?? "").toLowerCase();
      if (kind === "mode") {
        const map: Record<string, IntercityMode> = { flight: "FLIGHT", train: "RAIL", rail: "RAIL", bus: "BUS", cab: "DRIVE", car: "DRIVE" };
        const found = Object.entries(map).find(([k]) => val.includes(k));
        if (found) setIntercityMode(found[1]);
      } else if (kind === "transport" && budgetFittingTransport.length > 0) {
        const hit =
          val === "first" || val === "1"
            ? budgetFittingTransport[0]
            : val === "second" || val === "2"
              ? budgetFittingTransport[1]
              : val.includes("cheap")
                ? [...budgetFittingTransport].sort((a, b) => a.priceInr - b.priceInr)[0]
                : budgetFittingTransport.find((x) => x.id === val || x.title.toLowerCase().includes(val));
        if (hit) setSelectedTransportId(hit.id);
      } else if (kind === "hotel" && budgetHotels.length > 0) {
        const hit =
          val === "first" || val === "1"
            ? budgetHotels[0]
            : val === "second" || val === "2"
              ? budgetHotels[1]
              : val.includes("cheap")
                ? [...budgetHotels].sort((a, b) => a.totalStayInr - b.totalStayInr)[0]
                : val.includes("best") || val.includes("rated")
                  ? [...budgetHotels].sort((a, b) => b.rating - a.rating)[0]
                  : budgetHotels.find((x) => x.id === val || x.name.toLowerCase().includes(val));
        if (hit) setSelectedHotelId(hit.id);
      } else if (kind === "food" && budgetFoodOptions.length > 0) {
        const hit =
          val === "first" || val === "1"
            ? budgetFoodOptions[0]
            : val === "second" || val === "2"
              ? budgetFoodOptions[1]
              : val.includes("cheap")
                ? [...budgetFoodOptions].sort((a, b) => a.dailyPriceInr - b.dailyPriceInr)[0]
                : val.includes("best") || val.includes("rated")
                  ? [...budgetFoodOptions].sort((a, b) => b.rating - a.rating)[0]
                  : budgetFoodOptions.find((x) => x.id === val || x.name.toLowerCase().includes(val));
        if (hit) {
          setSelectedFoodIds((prev) => (prev.includes(hit.id) ? prev : [...prev, hit.id]));
        }
      } else if (kind === "place") {
        const targetDay = Math.max(1, Number(action.day ?? p.day ?? 1));
        const rawPlace = String(p.value ?? "").trim();
        if (rawPlace) {
          setDayPlaces((prev) => {
            const list = prev[targetDay] ?? [];
            return list.includes(rawPlace) ? prev : { ...prev, [targetDay]: [...list, rawPlace] };
          });
        }
      }
    } else if (action.type === "trigger_ui_control") {
      const ctrl = String(p.control ?? "");
      if (ctrl === "wizard_back") setStep((s) => Math.max(0, s - 1));
      else if (ctrl === "wizard_continue") handleNext();
      else if (ctrl === "swap_cities") {
        setOrigin(destination);
        setDestination(origin);
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lastUIControlEvent?.id]);

  const handleDownloadPlan = () => {
    const payload = {
      origin,
      destination,
      departure_date: departureDate || "TBD",
      return_date: returnDate || "TBD",
      travellers,
      total_budget_inr: totalBudget,
      budget_breakdown: {
        travel_mode_budget_inr: travelBudget,
        hotel_stay_budget_inr: hotelBudget,
        food_cafes_budget_inr: foodBudget,
        miscellaneous_budget_inr: miscBudget,
      },
      intercity_mode: intercityMode,
      selected_transport: selectedTransport?.title ?? "TBD",
      selected_hotel: selectedHotel ? `${selectedHotel.name} (₹${selectedHotel.totalStayInr})` : "To be selected in Command Centre",
      interests,
      day_wise_places: dayPlaces,
    };
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `travel-genie-${origin.toLowerCase()}-${destination.toLowerCase()}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  useEffect(() => {
    if (downloadNonce > 0) {
      handleDownloadPlan();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [downloadNonce]);

  const handleSubmit = () => {
    if (!validateStep(step) || isSubmitting) return;
    if (typeof window !== "undefined") {
      window.localStorage.setItem("tg_intercity_mode", intercityMode);
      window.localStorage.setItem("tg_day_places", JSON.stringify(dayPlaces));
      window.localStorage.setItem("tg_hotel_budget", String(hotelBudget));
      window.localStorage.setItem("tg_food_budget", String(foodBudget));
      window.localStorage.setItem("tg_misc_budget", String(miscBudget));
      window.localStorage.setItem("tg_nights", String(nights));
      if (selectedTransport) {
        window.localStorage.setItem("tg_selected_transport", JSON.stringify(selectedTransport));
      }
      if (selectedHotel) {
        window.localStorage.setItem("tg_selected_hotel", JSON.stringify(selectedHotel));
      }
    }
    const routeMode =
      INTERCITY_MODES.find((m) => m.value === intercityMode)?.routeMode ?? "DRIVE";
    onSubmit({
      origin,
      destination,
      departure_date: departureDate,
      return_date: returnDate,
      travellers,
      interests,
      budget: totalBudget,
      currency: "INR",
      travel_mode: routeMode,
    });
  };

  const dayList = Array.from({ length: Math.max(1, durationDays || 3) }, (_, i) => i + 1);

  const ModeIcon =
    intercityMode === "FLIGHT"
      ? Plane
      : intercityMode === "RAIL"
      ? Train
      : intercityMode === "BUS"
      ? Bus
      : Car;

  return (
    <div
      className={`tg-glass-card mx-auto w-full space-y-5 rounded-2xl border border-white/60 bg-white/20 p-6 text-slate-950 ring-1 ring-slate-950/15 shadow-[inset_0_1px_0_rgba(255,255,255,0.75),inset_0_-1px_0_rgba(15,23,42,0.08),0_10px_32px_rgba(15,23,42,0.18)] backdrop-blur-md transition-all ${
        step === 3 ? "max-w-4xl" : "max-w-3xl"
      }`}
    >
      {/* Stepper Header */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border pb-4">
        {steps.map((label, idx) => (
          <button
            key={label}
            type="button"
            onClick={() => idx < step && setStep(idx)}
            className="flex items-center gap-1.5 text-left"
          >
            <span
              className={`flex h-6 w-6 items-center justify-center rounded-full text-xs font-semibold ${
                idx === step
                  ? "bg-accent text-white"
                  : idx < step
                  ? "bg-accent/20 text-accent"
                  : "bg-surface-muted text-ink-muted"
              }`}
            >
              {idx + 1}
            </span>
            <span
              className={`hidden text-xs font-medium sm:inline ${
                idx === step ? "text-ink" : "text-ink-muted"
              }`}
            >
              {label}
            </span>
          </button>
        ))}
      </div>

      {validationError && <ErrorState title="Check your input" message={validationError} />}
      {submitError && <ErrorState title="Could not create trip" message={submitError} />}

      <motion.div
        key={step}
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.25, ease: "easeOut" }}
      >
        {step === 0 && (
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="flex flex-col gap-1.5">
              <label htmlFor="wizard-origin" className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
                {t.origin}
              </label>
              <select
                id="wizard-origin"
                value={origin}
                onChange={(e) => setOrigin(e.target.value)}
                className="rounded-lg border border-border bg-surface-muted px-3 py-2.5 text-sm font-medium text-ink focus:border-accent focus:outline-none"
              >
                {CITIES.map((c) => (
                  <option key={c.id} value={c.name}>
                    {c.name}, {c.state}
                  </option>
                ))}
              </select>
            </div>
            <div className="flex flex-col gap-1.5">
              <label htmlFor="wizard-dest" className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
                {t.destination}
              </label>
              <select
                id="wizard-dest"
                value={destination}
                onChange={(e) => setDestination(e.target.value)}
                className="rounded-lg border border-border bg-surface-muted px-3 py-2.5 text-sm font-medium text-ink focus:border-accent focus:outline-none"
              >
                {CITIES.map((c) => (
                  <option key={c.id} value={c.name}>
                    {c.name}, {c.state}
                  </option>
                ))}
              </select>
            </div>
          </div>
        )}

        {step === 1 && (
          <div className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="flex flex-col gap-1.5">
                <label htmlFor="wizard-dep" className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
                  Departure Date
                </label>
                <input
                  id="wizard-dep"
                  type="date"
                  value={departureDate}
                  onChange={(e) => setDepartureDate(e.target.value)}
                  className="rounded-lg border border-border bg-surface-muted px-3 py-2.5 text-sm text-ink focus:border-accent focus:outline-none"
                />
              </div>
              <div className="flex flex-col gap-1.5">
                <label htmlFor="wizard-ret" className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
                  Return Date
                </label>
                <input
                  id="wizard-ret"
                  type="date"
                  value={returnDate}
                  onChange={(e) => setReturnDate(e.target.value)}
                  className="rounded-lg border border-border bg-surface-muted px-3 py-2.5 text-sm text-ink focus:border-accent focus:outline-none"
                />
              </div>
            </div>
            {durationDays > 0 && (
              <p className="text-sm font-medium text-accent">
                Trip duration: {durationDays} {durationDays === 1 ? "day" : "days"}
              </p>
            )}
          </div>
        )}

        {step === 2 && (
          <div className="flex flex-col gap-1.5 sm:max-w-xs">
            <label htmlFor="wizard-travellers" className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
              Number of Travellers
            </label>
            <input
              id="wizard-travellers"
              type="number"
              min={1}
              max={50}
              value={travellers}
              onChange={(e) => setTravellers(Number(e.target.value))}
              className="rounded-lg border border-border bg-surface-muted px-3 py-2.5 text-sm text-ink focus:border-accent focus:outline-none"
            />
          </div>
        )}

        {/* STEP 4 (index 3): Stacked Budget Spending Planner & Mode Selection */}
        {step === 3 && (
          <div className="space-y-6">
            {externalDraft?.constraints && externalDraft.constraints.length > 0 && (
              <div className="flex flex-wrap items-center gap-1.5 rounded-xl border border-emerald-900/25 bg-emerald-900/10 px-3.5 py-2 text-xs">
                <span className="font-bold text-slate-950">Active Constraints:</span>
                {externalDraft.constraints.map((c) => (
                  <span
                    key={c}
                    className="rounded-full border border-emerald-900/30 bg-white/35 px-2.5 py-0.5 text-[11px] font-semibold capitalize text-slate-950"
                  >
                    {c.replace(/_/g, " ")}
                  </span>
                ))}
              </div>
            )}
            {/* Top Auto-Calculated Total Budget Banner */}
            <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-accent/35 bg-accent/10 p-4">
              <div className="space-y-1">
                <p className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-accent">
                  <Wallet className="h-4 w-4" />
                  Auto-Calculated Total Trip Budget
                </p>
                <p className="font-display text-2xl font-bold text-ink">
                  ₹{totalBudget.toLocaleString("en-IN")} INR
                </p>
              </div>
              <div className="flex flex-wrap gap-2 text-xs">
                <span className="rounded-lg border border-border bg-surface px-3 py-1.5 font-medium text-ink">
                  ₹{Math.round(totalBudget / Math.max(1, travellers)).toLocaleString("en-IN")} / person
                </span>
                <span className="rounded-lg border border-border bg-surface px-3 py-1.5 font-medium text-ink">
                  ₹{Math.round(totalBudget / activeDays).toLocaleString("en-IN")} / day ({activeDays} days)
                </span>
              </div>
            </div>

            {/* CARD 1: Travel Mode Budget + Dropdown + Selectable Transport Cards */}
            <div
              className={`space-y-4 rounded-2xl border p-5 transition-all ${
                externalDraft?.active_checkpoint === "travel_budget"
                  ? "border-emerald-700 bg-emerald-950/5 ring-2 ring-emerald-600/50"
                  : "border-border bg-surface-muted/50"
              }`}
            >
              <div className="flex flex-wrap items-end justify-between gap-4 border-b border-border pb-4">
                <div className="flex flex-col gap-1.5 sm:w-56">
                  <label htmlFor="wizard-travel-budget" className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
                    1. Travel Mode Budget (INR)
                  </label>
                  <input
                    id="wizard-travel-budget"
                    type="number"
                    min={0}
                    step={500}
                    value={travelBudget}
                    onChange={(e) => setTravelBudget(Math.max(0, Number(e.target.value)))}
                    className="rounded-lg border border-border bg-surface px-3 py-2 text-sm font-semibold text-ink focus:border-accent focus:outline-none"
                  />
                </div>

                <div className="flex flex-1 flex-col gap-1.5 min-w-[220px]">
                  <label htmlFor="wizard-mode" className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
                    Select Travel Mode
                  </label>
                  <select
                    id="wizard-mode"
                    value={intercityMode}
                    onChange={(e) => {
                      const nextMode = e.target.value as IntercityMode;
                      setIntercityMode(nextMode);
                    }}
                    className="w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm font-medium text-ink focus:border-accent focus:outline-none"
                  >
                    {INTERCITY_MODES.map((m) => (
                      <option key={m.value} value={m.value}>
                        {m.label}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              {budgetFittingTransport.length === 0 && (
                <p className="rounded-xl border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs font-semibold text-amber-800">
                  No {intercityMode.toLowerCase()} options fit under ₹{travelBudget.toLocaleString("en-IN")}. Increase Travel Mode Budget to at least ₹{Math.min(...transportCards.map((t) => t.priceInr)).toLocaleString("en-IN")} (or switch mode) to unlock selection.
                </p>
              )}

              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                {transportCards.map((opt) => {
                  const fits = opt.priceInr <= travelBudget;
                  const isSelected = fits && selectedTransport?.id === opt.id;
                  return (
                    <button
                      key={opt.id}
                      type="button"
                      disabled={!fits}
                      onClick={() => fits && setSelectedTransportId(opt.id)}
                      className={`overflow-hidden rounded-xl border text-left transition-all ${
                        !fits
                          ? "cursor-not-allowed border-border/50 bg-surface/40 opacity-55"
                          : isSelected
                          ? "border-accent bg-accent/10 ring-2 ring-accent/40"
                          : "border-border bg-surface hover:border-accent/50"
                      }`}
                    >
                      <div className="relative h-24 w-full overflow-hidden">
                        <img
                          src={opt.imageUrl}
                          alt={opt.title}
                          className="h-full w-full object-cover"
                        />
                        <span className="absolute left-2 top-2 inline-flex items-center gap-1 rounded-full bg-stone-950/80 px-2 py-0.5 text-[10px] font-semibold text-white">
                          <ModeIcon className="h-3 w-3 text-emerald-400" />
                          {opt.mode}
                        </span>
                        {!fits ? (
                          <span className="absolute right-2 top-2 rounded-full bg-rose-900/90 px-2 py-0.5 text-[10px] font-semibold text-white">
                            Needs ₹{opt.priceInr.toLocaleString("en-IN")}
                          </span>
                        ) : isSelected ? (
                          <span className="absolute right-2 top-2 inline-flex items-center gap-1 rounded-full bg-accent px-2 py-0.5 text-[10px] font-semibold text-white">
                            <Check className="h-3 w-3" />
                            Selected
                          </span>
                        ) : null}
                      </div>
                      <div className="space-y-1 p-3 text-xs">
                        <p className="truncate font-semibold text-ink">{opt.title}</p>
                        <p className="truncate text-[11px] text-ink-muted">{opt.subtitle}</p>
                        <div className="flex items-center justify-between pt-1">
                          <span className={`font-semibold ${fits ? "text-accent" : "text-amber-500"}`}>
                            ₹{opt.priceInr.toLocaleString("en-IN")}
                          </span>
                          <span className="text-[11px] text-ink-muted">{opt.duration}</span>
                        </div>
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>

            {/* CARD 2: Staying Hotel Budget + Selectable Hotel Cards with Images */}
            <div
              className={`space-y-4 rounded-2xl border p-5 transition-all ${
                externalDraft?.active_checkpoint === "hotel_budget"
                  ? "border-emerald-700 bg-emerald-950/5 ring-2 ring-emerald-600/50"
                  : "border-border bg-surface-muted/50"
              }`}
            >
              <div className="flex flex-wrap items-end justify-between gap-4 border-b border-border pb-4">
                <div className="flex flex-col gap-1.5 sm:w-56">
                  <label htmlFor="wizard-hotel-budget" className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
                    2. Staying Hotel Budget (INR)
                  </label>
                  <input
                    id="wizard-hotel-budget"
                    type="number"
                    min={0}
                    step={500}
                    value={hotelBudget}
                    onChange={(e) => setHotelBudget(Math.max(0, Number(e.target.value)))}
                    className="rounded-lg border border-border bg-surface px-3 py-2 text-sm font-semibold text-ink focus:border-accent focus:outline-none"
                  />
                </div>
                <p className="flex items-center gap-1.5 text-xs text-ink-muted">
                  <Hotel className="h-3.5 w-3.5 text-accent" />
                  Showing stays in {destCity.name} for {nights} night{nights > 1 ? "s" : ""} under ₹{hotelBudget.toLocaleString("en-IN")}
                </p>
              </div>

              {budgetHotels.length === 0 && (
                <p className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-3 text-xs font-semibold text-amber-800">
                  No stays fit under ₹{hotelBudget.toLocaleString("en-IN")} for {nights} nights. Increase Staying Hotel Budget to at least ₹{Math.min(...allHotels.map((h) => h.totalStayInr)).toLocaleString("en-IN")} to unlock selection.
                </p>
              )}
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                {allHotels.map((h) => {
                  const fits = h.totalStayInr <= hotelBudget;
                  const isSelected = fits && selectedHotel?.id === h.id;
                  return (
                    <button
                      key={h.id}
                      type="button"
                      disabled={!fits}
                      onClick={() => fits && setSelectedHotelId(h.id)}
                      className={`overflow-hidden rounded-xl border text-left transition-all ${
                        !fits
                          ? "cursor-not-allowed border-border/50 bg-surface/40 opacity-55"
                          : isSelected
                          ? "border-accent bg-accent/10 ring-2 ring-accent/40"
                          : "border-border bg-surface hover:border-accent/50"
                      }`}
                    >
                      <div className="relative h-28 w-full overflow-hidden">
                        <img
                          src={h.imageUrl}
                          alt={h.name}
                          className="h-full w-full object-cover"
                        />
                        {!fits ? (
                          <span className="absolute right-2 top-2 rounded-full bg-rose-900/90 px-2 py-0.5 text-[10px] font-semibold text-white">
                            Needs ₹{h.totalStayInr.toLocaleString("en-IN")}
                          </span>
                        ) : isSelected ? (
                          <span className="absolute right-2 top-2 inline-flex items-center gap-1 rounded-full bg-accent px-2 py-0.5 text-[10px] font-semibold text-white">
                            <Check className="h-3 w-3" />
                            Selected
                          </span>
                        ) : null}
                      </div>
                        <div className="space-y-1 p-3 text-xs">
                          <div className="flex items-start justify-between gap-2">
                            <p className="font-semibold text-ink">{h.name}</p>
                            <span className="inline-flex shrink-0 items-center gap-0.5 text-[11px] font-medium text-amber-500">
                              <Star className="h-3 w-3 fill-amber-400 text-amber-400" />
                              {h.rating}
                            </span>
                          </div>
                          <p className="text-[11px] text-ink-muted">{h.tier}</p>
                          <p className="pt-1 font-semibold text-accent">
                            ₹{h.totalStayInr.toLocaleString("en-IN")} total (₹{h.nightlyInr.toLocaleString("en-IN")}/night)
                          </p>
                        </div>
                      </button>
                    );
                  })}
                </div>
            </div>

            {/* CARD 3: Food & Cafes Budget + Selectable Food & Cafe Cards (Images + Ratings + Per-Day Pricing) */}
            <div
              className={`space-y-4 rounded-2xl border p-5 transition-all ${
                externalDraft?.active_checkpoint === "food_budget"
                  ? "border-emerald-700 bg-emerald-950/5 ring-2 ring-emerald-600/50"
                  : "border-border bg-surface-muted/50"
              }`}
            >
              <div className="flex flex-wrap items-end justify-between gap-4 border-b border-border pb-4">
                <div className="flex flex-col gap-1.5 sm:w-56">
                  <label htmlFor="wizard-food-budget" className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
                    3. Food & Cafes Budget (INR)
                  </label>
                  <input
                    id="wizard-food-budget"
                    type="number"
                    min={0}
                    step={500}
                    value={foodBudget}
                    onChange={(e) => setFoodBudget(Math.max(0, Number(e.target.value)))}
                    className="rounded-lg border border-border bg-surface px-3 py-2 text-sm font-semibold text-ink focus:border-accent focus:outline-none"
                  />
                </div>
                <p className="flex items-center gap-1.5 text-xs font-medium text-accent">
                  <Utensils className="h-3.5 w-3.5" />
                  Daily Food Cap: ₹{perDayFoodBudget.toLocaleString("en-IN")}/day ({travellers} pax)
                </p>
              </div>

              {budgetFoodOptions.length === 0 && (
                <p className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-3 text-xs font-semibold text-amber-800">
                  No cafes fit under ₹{perDayFoodBudget.toLocaleString("en-IN")}/day. Increase Food & Cafes Budget to unlock dining selections.
                </p>
              )}
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                {foodCafeOptions.map((f) => {
                  const fits = f.dailyPriceInr <= perDayFoodBudget;
                  const isSelected = fits && selectedFoodIds.includes(f.id);
                  return (
                    <button
                      key={f.id}
                      type="button"
                      disabled={!fits}
                      onClick={() => fits && toggleFoodSelection(f.id)}
                      className={`overflow-hidden rounded-xl border text-left transition-all ${
                        !fits
                          ? "cursor-not-allowed border-border/50 bg-surface/40 opacity-55"
                          : isSelected
                          ? "border-accent bg-accent/10 ring-2 ring-accent/40"
                          : "border-border bg-surface hover:border-accent/50"
                      }`}
                    >
                      <div className="relative h-24 w-full overflow-hidden">
                        <img
                          src={f.imageUrl}
                          alt={f.name}
                          className="h-full w-full object-cover"
                        />
                        {f.priceTier && (
                          <span className="absolute left-2 top-2 rounded-full bg-stone-950/80 px-2 py-0.5 text-[10px] font-semibold text-white">
                            {f.priceTier}
                          </span>
                        )}
                        {!fits ? (
                          <span className="absolute right-2 top-2 rounded-full bg-rose-900/90 px-2 py-0.5 text-[10px] font-semibold text-white">
                            ₹{f.dailyPriceInr.toLocaleString("en-IN")}/day
                          </span>
                        ) : isSelected ? (
                          <span className="absolute right-2 top-2 inline-flex items-center gap-1 rounded-full bg-accent px-2 py-0.5 text-[10px] font-semibold text-white">
                            <Check className="h-3 w-3" />
                            Saved
                          </span>
                        ) : null}
                      </div>
                      <div className="space-y-1 p-3 text-xs">
                        <div className="flex items-start justify-between gap-2">
                          <p className="font-semibold text-ink">{f.name}</p>
                          <span className="inline-flex shrink-0 items-center gap-0.5 text-[11px] font-semibold text-amber-700">
                            <Star className="h-3 w-3 fill-amber-500 text-amber-500" />
                            {f.rating.toFixed(1)}/5
                          </span>
                        </div>
                        <p className="text-[11px] text-ink-muted">{f.cuisine}</p>
                        <div className="flex items-center justify-between pt-1">
                          <span className="font-semibold text-accent">
                            ~₹{f.dailyPriceInr.toLocaleString("en-IN")} / day
                          </span>
                          {f.reviewCount && (
                            <span className="text-[10px] text-ink-muted">
                              {f.reviewCount.toLocaleString("en-IN")} reviews
                            </span>
                          )}
                        </div>
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>

            {/* CARD 4: Miscellaneous Budget */}
            <div
              className={`space-y-3 rounded-2xl border p-5 transition-all ${
                externalDraft?.active_checkpoint === "misc_budget"
                  ? "border-emerald-700 bg-emerald-950/5 ring-2 ring-emerald-600/50"
                  : "border-border bg-surface-muted/50"
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-4">
                <div className="flex flex-col gap-1.5 sm:w-56">
                  <label htmlFor="wizard-misc-budget" className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
                    4. Miscellaneous Budget (INR)
                  </label>
                  <input
                    id="wizard-misc-budget"
                    type="number"
                    min={0}
                    step={500}
                    value={miscBudget}
                    onChange={(e) => setMiscBudget(Math.max(0, Number(e.target.value)))}
                    className="rounded-lg border border-border bg-surface px-3 py-2 text-sm font-semibold text-ink focus:border-accent focus:outline-none"
                  />
                </div>
                <p className="flex-1 text-xs text-ink-muted">
                  Covers local Ola cabs, monument entry tickets, shopping, and emergency buffer across {activeDays} days.
                </p>
              </div>
            </div>

            {/* Interests */}
            <div className="space-y-2">
              <span className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
                Interests tailored for {destCity.name}
              </span>
              <div className="flex flex-wrap gap-1.5">
                {cityTailoredInterests.map((cat) => (
                  <button
                    key={cat}
                    type="button"
                    onClick={() => toggleInterest(cat)}
                    className={`rounded-full px-3 py-1 text-xs font-medium transition-colors ${
                      interests.includes(cat)
                        ? "bg-accent text-white"
                        : "border border-border bg-surface-muted text-ink-muted hover:text-ink"
                    }`}
                  >
                    {cat}
                  </button>
                ))}
              </div>
            </div>
          </div>
        )}

        {step === 4 && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-xs text-ink-muted">
                Type places day-wise or let AI fill all {Math.max(1, durationDays || 3)} days from {famousPlacesForCity.length} famous {destCity.name} spots.
              </p>
              <button
                type="button"
                onClick={handleAiAutoFillPlaces}
                className="inline-flex items-center gap-1.5 rounded-lg border border-accent/40 bg-accent/15 px-3 py-1.5 text-xs font-semibold text-accent transition-colors hover:bg-accent/25"
              >
                <Sparkles className="h-3.5 w-3.5" />
                {t.aiAutoFill} ({Math.max(1, durationDays || 3)} Days)
              </button>
            </div>

            <div className="rounded-xl border border-border bg-surface-muted/50 p-2.5">
              <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
                Top {famousPlacesForCity.length} Famous Places in {destCity.name} (click to add to Day 1 or type below)
              </p>
              <div className="flex max-h-20 flex-wrap gap-1.5 overflow-y-auto">
                {famousPlacesForCity.map((place) => (
                  <button
                    key={place}
                    type="button"
                    onClick={() =>
                      setDayPlaces((prev) => {
                        const targetDay = 1;
                        const existing = prev[targetDay] ?? [];
                        if (existing.includes(place)) return prev;
                        return { ...prev, [targetDay]: [...existing, place] };
                      })
                    }
                    className="rounded-full border border-border bg-surface px-2.5 py-0.5 text-[11px] text-ink-muted transition-colors hover:border-accent/50 hover:text-accent"
                  >
                    + {place}
                  </button>
                ))}
              </div>
            </div>

            <div className="max-h-60 space-y-3 overflow-y-auto pr-1">
              {dayList.map((day) => (
                <div key={day} className="space-y-2 rounded-xl border border-border bg-surface-muted/60 p-3">
                  <p className="text-xs font-semibold uppercase tracking-wider text-accent">
                    Day {day}
                  </p>
                  <div className="flex gap-2">
                    <input
                      type="text"
                      value={placeDrafts[day] ?? ""}
                      onChange={(e) =>
                        setPlaceDrafts((prev) => ({ ...prev, [day]: e.target.value }))
                      }
                      onKeyDown={(e) => e.key === "Enter" && (e.preventDefault(), handleAddPlace(day))}
                      placeholder={`Add a place in ${destCity.name} for Day ${day}...`}
                      className="flex-1 rounded-lg border border-border bg-surface px-3 py-1.5 text-xs text-ink placeholder:text-ink-muted focus:border-accent focus:outline-none"
                    />
                    <button
                      type="button"
                      onClick={() => handleAddPlace(day)}
                      className="inline-flex items-center gap-1 rounded-lg bg-accent px-3 py-1.5 text-xs font-semibold text-white hover:opacity-90"
                    >
                      <Plus className="h-3.5 w-3.5" />
                      {t.addPlace}
                    </button>
                  </div>
                  {(dayPlaces[day] ?? []).length > 0 && (
                    <div className="flex flex-wrap gap-1.5 pt-1">
                      {(dayPlaces[day] ?? []).map((p, idx) => (
                        <span
                          key={`${p}-${idx}`}
                          className="inline-flex items-center gap-1.5 rounded-full border border-border bg-surface px-2.5 py-0.5 text-xs text-ink"
                        >
                          {p}
                          <button
                            type="button"
                            onClick={() => handleRemovePlace(day, idx)}
                            aria-label={`Remove ${p}`}
                            className="text-ink-muted hover:text-rose-500"
                          >
                            <Trash2 className="h-3 w-3" />
                          </button>
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}

        {step === 5 && (
          <div className="space-y-3">
            <dl className="grid gap-3 rounded-xl border border-border bg-surface-muted/60 p-4 text-sm sm:grid-cols-2">
              <div>
                <dt className="text-xs text-ink-muted">Route & Selected Transport</dt>
                <dd className="font-semibold text-ink">
                  {origin} → {destination} ({selectedTransport?.title ?? intercityMode})
                </dd>
              </div>
              <div>
                <dt className="text-xs text-ink-muted">Dates</dt>
                <dd className="font-semibold text-ink">
                  {departureDate} to {returnDate} ({durationDays} days)
                </dd>
              </div>
              <div>
                <dt className="text-xs text-ink-muted">Travellers & Total Budget</dt>
                <dd className="font-semibold text-ink">
                  {travellers} travellers • ₹{totalBudget.toLocaleString("en-IN")} INR
                </dd>
              </div>
              <div>
                <dt className="text-xs text-ink-muted">Hotel (≤ ₹{hotelBudget.toLocaleString("en-IN")})</dt>
                <dd className="font-semibold text-ink">
                  {selectedHotel ? `${selectedHotel.name} (₹${selectedHotel.totalStayInr.toLocaleString("en-IN")})` : "Flexible / Search Live"}
                </dd>
              </div>
              <div className="sm:col-span-2">
                <dt className="text-xs text-ink-muted">Budget Breakdown</dt>
                <dd className="mt-0.5 text-xs text-ink-muted">
                  Travel: ₹{travelBudget.toLocaleString("en-IN")} • Hotel: ₹{hotelBudget.toLocaleString("en-IN")} • Food: ₹{foodBudget.toLocaleString("en-IN")} • Misc: ₹{miscBudget.toLocaleString("en-IN")}
                </dd>
              </div>
              <div className="sm:col-span-2">
                <dt className="text-xs text-ink-muted">Planned Day-wise Places</dt>
                <dd className="mt-1 space-y-1 text-xs text-ink-muted">
                  {dayList.map((d) => (
                    <div key={d}>
                      <span className="font-semibold text-accent">Day {d}:</span>{" "}
                      {(dayPlaces[d] ?? []).length > 0
                        ? (dayPlaces[d] ?? []).join(", ")
                        : "Smartly ordered stops"}
                    </div>
                  ))}
                </dd>
              </div>
            </dl>
          </div>
        )}
      </motion.div>

      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border pt-4">
        <Button
          variant="secondary"
          onClick={() => setStep((s) => Math.max(0, s - 1))}
          disabled={step === 0 || isSubmitting}
        >
          {t.back}
        </Button>

        <div className="flex flex-wrap gap-2">
          {step === steps.length - 1 && (
            <Button variant="secondary" onClick={handleDownloadPlan} disabled={isSubmitting}>
              <Download className="h-4 w-4" />
              {t.downloadPlan}
            </Button>
          )}
          {step < steps.length - 1 ? (
            <Button variant="primary" onClick={handleNext}>
              {t.continueBtn}
            </Button>
          ) : (
            <Button variant="primary" onClick={handleSubmit} disabled={isSubmitting}>
              {isSubmitting ? "Creating Trip..." : t.createTrip}
            </Button>
          )}
        </div>
      </div>
    </div>
  );
}
