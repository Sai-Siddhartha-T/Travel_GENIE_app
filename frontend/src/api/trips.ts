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
  tripId: string,
  payload: DecisionRequest
): Promise<DecisionResponse> {
  return apiFetch<DecisionResponse>(`/api/trips/${tripId}/decision`, {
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
