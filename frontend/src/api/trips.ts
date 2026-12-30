import { apiFetch, setTripToken } from "./client";
import type {
  ConversationMessageCreateResponse,
  ConversationResponse,
  DecisionRequest,
  DecisionResponse,
  ItineraryResponse,
  TripCreateRequest,
  TripCreateResponse,
  TripResponse,
  WorkflowSummary,
} from "../types/api";

export async function createTrip(payload: TripCreateRequest): Promise<TripCreateResponse> {
  const res = await apiFetch<TripCreateResponse>("/api/trips", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  if (!res.trip_id || !res.access_token) {
    throw new Error("Invalid server response: missing trip_id or access_token");
  }
  setTripToken(res.trip_id, res.access_token);
  return res;
}

export async function getTrip(tripId: string): Promise<TripResponse> {
  return apiFetch<TripResponse>(`/api/trips/${tripId}`, { tripId });
}

export async function getTripWorkflow(tripId: string): Promise<WorkflowSummary> {
  return apiFetch<WorkflowSummary>(`/api/trips/${tripId}/workflow`, { tripId });
}

export async function getTripItinerary(tripId: string): Promise<ItineraryResponse> {
  return apiFetch<ItineraryResponse>(`/api/trips/${tripId}/itinerary`, { tripId });
}

export async function submitDecision(
  workflowId: string,
  tripId: string,
  payload: DecisionRequest
): Promise<DecisionResponse> {
  return apiFetch<DecisionResponse>(`/api/workflows/${workflowId}/decisions`, {
    method: "POST",
    tripId,
    body: JSON.stringify(payload),
  });
}

export async function getConversation(tripId: string): Promise<ConversationResponse> {
  return apiFetch<ConversationResponse>(`/api/trips/${tripId}/conversation`, { tripId });
}

export async function postConversationMessage(
  tripId: string,
  content: string,
  idempotencyKey?: string
): Promise<ConversationMessageCreateResponse> {
  return apiFetch<ConversationMessageCreateResponse>(
    `/api/trips/${tripId}/conversation/messages`,
    {
      method: "POST",
      tripId,
      body: JSON.stringify({
        content,
        idempotency_key: idempotencyKey ?? `msg-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
      }),
    }
  );
}

export async function searchTripTransport(
  tripId: string,
  modes: ("flight" | "train" | "bus")[] = ["flight", "train", "bus"]
): Promise<{ ranked_options?: Array<{ candidate: Record<string, unknown>; explanation: string; total_fare_paise?: number }> }> {
  return apiFetch(`/api/trips/${tripId}/transport/search`, {
    method: "POST",
    tripId,
    body: JSON.stringify({ modes }),
  });
}

export async function searchTripHotels(
  tripId: string,
  maxNightlyPriceInr?: number
): Promise<Array<{ candidate: Record<string, unknown>; explanation: string; comparable_nightly_paise?: number }>> {
  return apiFetch(`/api/trips/${tripId}/hotels/discover`, {
    method: "POST",
    tripId,
    body: JSON.stringify(maxNightlyPriceInr ? { max_nightly_price_inr: maxNightlyPriceInr } : {}),
  });
}

export async function searchTripRestaurants(
  tripId: string,
  vegetarianOnly = false
): Promise<Array<{ candidate: Record<string, unknown>; explanation: string }>> {
  return apiFetch(`/api/trips/${tripId}/restaurants/discover`, {
    method: "POST",
    tripId,
    body: JSON.stringify({ vegetarian_only: vegetarianOnly }),
  });
}

export interface IndiaFlightItem {
  candidate_id: string;
  provider: string;
  carrier: string;
  flight_number: string;
  departure_airport: string;
  arrival_airport: string;
  departure_time: string;
  arrival_time: string;
  duration_minutes: number;
  stops: number;
  fare_paise?: number | null;
  currency?: string | null;
  price_verification: string;
  source: string;
}

export async function searchIndiaFlights(
  origin: string,
  destination: string,
  travelDate: string,
  passengers = 1
): Promise<{
  origin: string;
  destination: string;
  travel_date: string;
  flights: IndiaFlightItem[];
  error?: string;
}> {
  const qs = new URLSearchParams({
    origin,
    destination,
    travel_date: travelDate,
    passengers: String(passengers),
  });
  return apiFetch(`/api/flights/search?${qs.toString()}`, { method: "GET" });
}

export interface CatalogTravelModeItem {
  id: string;
  mode_type: "FLIGHT" | "RAIL" | "BUS";
  origin_city: string;
  destination_city: string;
  provider_name: string;
  service_code: string;
  tier: "budget" | "standard" | "premium" | "luxury";
  cabin_class: string;
  departure_time: string;
  arrival_time: string;
  duration_label: string;
  price_inr: number;
  amenities: string[];
  image_url: string;
}

export interface CatalogHotelItem {
  id: string;
  city_id: string;
  city_name: string;
  hotel_name: string;
  tier: "budget" | "standard" | "premium" | "luxury";
  star_rating: number;
  nightly_inr: number;
  neighbourhood: string;
  amenities: string[];
  description: string;
  image_url: string;
}

export interface CatalogFoodItem {
  id: string;
  city_id: string;
  city_name: string;
  name: string;
  category: string;
  signature_dish: string;
  avg_cost_for_two_inr: number;
  rating: number;
  review_count?: number;
  price_tier?: string;
  neighbourhood: string;
  image_url: string;
  source_url: string;
}

export interface TravellerFormDetails {
  full_name: string;
  age: number;
  gender: string;
  id_type: string;
  id_number: string;
  phone: string;
  email: string;
  seat_preference: string;
  meal_preference: string;
  room_preference: string;
  check_in_time: string;
  special_requests: string;
  origin?: string;
  destination?: string;
  cabin_class?: string;
  departure_time?: string;
  arrival_time?: string;
}

export interface BookingFormRecord {
  id: string;
  trip_id: string;
  travel_mode_id: string;
  travel_mode_type: string;
  provider_name: string;
  service_code: string;
  travel_price_inr: number;
  hotel_id: string;
  hotel_name: string;
  hotel_nightly_inr: number;
  nights: number;
  total_amount_inr: number;
  traveller_details: TravellerFormDetails;
  status: string;
}

export interface BookingTicketRecord {
  id: string;
  trip_id: string;
  form_id: string;
  razorpay_order_id: string;
  razorpay_payment_id: string;
  payment_status: string;
  amount_paise: number;
  currency: string;
  travel_pnr: string;
  travel_ticket: Record<string, unknown>;
  hotel_confirmation_code: string;
  hotel_voucher: Record<string, unknown>;
  provider_execution_mode: string;
  created_at: string;
}

export async function getCatalogTravelModes(
  origin: string,
  destination: string,
  modeType?: string,
  maxBudget?: number
): Promise<{ origin: string; destination: string; items: CatalogTravelModeItem[] }> {
  const qs = new URLSearchParams({ origin, destination });
  if (modeType) qs.set("mode_type", modeType);
  if (maxBudget && maxBudget > 0) qs.set("max_budget", String(maxBudget));
  return apiFetch(`/api/v1/catalog/travel-modes?${qs.toString()}`, { method: "GET" });
}

export async function getCatalogHotels(
  city: string,
  maxBudget?: number
): Promise<{ city: string; items: CatalogHotelItem[] }> {
  const qs = new URLSearchParams({ city });
  if (maxBudget && maxBudget > 0) qs.set("max_budget", String(maxBudget));
  return apiFetch(`/api/v1/catalog/hotels?${qs.toString()}`, { method: "GET" });
}

export async function getCatalogFood(
  city: string
): Promise<{ city: string; items: CatalogFoodItem[] }> {
  const qs = new URLSearchParams({ city });
  return apiFetch(`/api/v1/catalog/food?${qs.toString()}`, { method: "GET" });
}

export interface OfficialAirlineFlightItem {
  airline: string;
  carrier_code: string;
  flight_number: string;
  origin: string;
  destination: string;
  origin_iata: string;
  destination_iata: string;
  travel_date: string;
  departure_time: string;
  arrival_time: string;
  duration_label: string;
  stops: number;
  fare_per_pax_inr: number;
  total_fare_inr: number;
  official_booking_url: string;
  source: string;
}

export async function getOfficialIndianFlights(
  origin: string,
  destination: string,
  travelDate: string,
  passengers = 1
): Promise<{ origin: string; destination: string; items: OfficialAirlineFlightItem[] }> {
  const qs = new URLSearchParams({
    origin,
    destination,
    travel_date: travelDate,
    passengers: String(passengers),
  });
  return apiFetch(`/api/v1/flights/official?${qs.toString()}`, { method: "GET" });
}

export interface NearbyGpsFoodItem {
  id: string;
  name: string;
  category: string;
  source: string;
  distance_km: number;
  address: string;
  estimated_daily_inr: number | null;
  maps_url: string;
}

export async function getNearbyGpsFood(
  lat: number,
  lng: number,
  maxBudget: number,
  travellers = 1
): Promise<{
  lat: number;
  lng: number;
  max_budget: number;
  source: string;
  items: NearbyGpsFoodItem[];
}> {
  const qs = new URLSearchParams({
    lat: String(lat),
    lng: String(lng),
    max_budget: String(maxBudget),
    travellers: String(travellers),
  });
  return apiFetch(`/api/v1/catalog/food/nearby?${qs.toString()}`, { method: "GET" });
}

export async function getTripBookingStatus(
  tripId: string
): Promise<{ form: BookingFormRecord | null; ticket: BookingTicketRecord | null }> {
  return apiFetch(`/api/v1/trips/${tripId}/booking-status`, { method: "GET", tripId });
}

export async function saveTripBookingForm(
  tripId: string,
  payload: {
    travel_mode_id: string;
    travel_mode_type: string;
    provider_name: string;
    service_code: string;
    travel_price_inr: number;
    hotel_id: string;
    hotel_name: string;
    hotel_nightly_inr: number;
    nights: number;
    traveller_details: TravellerFormDetails;
  }
): Promise<{ form: BookingFormRecord }> {
  return apiFetch(`/api/v1/trips/${tripId}/booking-form`, {
    method: "POST",
    tripId,
    body: JSON.stringify(payload),
  });
}

export async function createTripRazorpayOrder(tripId: string): Promise<{
  order_id: string;
  key_id: string;
  amount_paise: number;
  amount_inr: number;
  currency: string;
  mode: string;
  razorpay_source: string;
  form: BookingFormRecord;
}> {
  return apiFetch(`/api/v1/trips/${tripId}/razorpay/create-order`, {
    method: "POST",
    tripId,
  });
}

export async function completeTripRazorpayPayment(
  tripId: string,
  payload: {
    order_id: string;
    payment_method: string;
    origin: string;
    destination: string;
    departure_date: string;
    return_date: string;
  }
): Promise<{ status: string; ticket: BookingTicketRecord; form: BookingFormRecord }> {
  return apiFetch(`/api/v1/trips/${tripId}/razorpay/complete-payment`, {
    method: "POST",
    tripId,
    body: JSON.stringify(payload),
  });
}
