import { apiFetch, setTripToken } from "./client";

export interface PlatformDestination {
  id: string;
  name: string;
  state: string;
  region: string;
  airport_code: string;
  destination_type: string;
  latitude: number;
  longitude: number;
  planning_radius_km: number;
  default_hub_name: string;
  aliases: string[];
  categories: string[];
  languages: string[];
  description: string;
  visual_theme: string;
  accent_color: string;
  landmark_style: string;
  is_original_twenty: boolean;
  hero_image_url: string | null;
  landmark_names: string[];
  provider_coverage_notes: string;
}

export async function listAllDestinations(): Promise<{
  count: number;
  max_multi_destinations: number;
  items: PlatformDestination[];
}> {
  return apiFetch("/api/v1/destinations", { method: "GET" });
}

export async function createWithinCityTrip(payload: {
  destination: string;
  departure_date: string;
  return_date: string;
  travellers: number;
  budget: number;
  interests: string[];
  pinned_places?: string[];
}): Promise<{
  trip_id: string;
  trip_access_token: string;
  trip_mode: string;
  destination: string;
  total_days: number;
  itinerary_version: number;
}> {
  const res = await apiFetch<{
    trip_id: string;
    trip_access_token: string;
    trip_mode: string;
    destination: string;
    total_days: number;
    itinerary_version: number;
  }>("/api/v1/trips/within-city", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  setTripToken(res.trip_id, res.trip_access_token);
  if (typeof window !== "undefined") {
    window.localStorage.setItem("tg_last_trip_id", res.trip_id);
  }
  return res;
}

export interface MultiStopInput {
  destination: string;
  stay_days: number;
  transport_mode_in?: string | null;
  allocated_budget?: number | null;
  pinned_places?: string[];
}

export async function createMultiDestinationTrip(payload: {
  destinations: MultiStopInput[];
  start_date: string;
  travellers: number;
  total_budget: number;
  interests: string[];
}): Promise<{
  trip_id: string;
  trip_access_token: string;
  trip_mode: string;
  route_label: string;
  total_days: number;
  itinerary_version: number;
}> {
  const res = await apiFetch<{
    trip_id: string;
    trip_access_token: string;
    trip_mode: string;
    route_label: string;
    total_days: number;
    itinerary_version: number;
  }>("/api/v1/trips/multi-destination", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  setTripToken(res.trip_id, res.trip_access_token);
  if (typeof window !== "undefined") {
    window.localStorage.setItem("tg_last_trip_id", res.trip_id);
  }
  return res;
}

export interface TripProgressSnapshot {
  trip_id: string;
  trip_mode: "within_city" | "multi_destination" | "city_to_city" | (string & {});
  origin: string | null;
  destination: string;
  departure_date: string;
  return_date: string;
  total_days: number;
  status: string;
  current_day: number;
  current_destination_id: string | null;
  current_version: number;
  last_approved_version: number | null;
  counts: { completed: number; in_progress: number; skipped: number; upcoming: number };
  days: Array<{
    day: number;
    date: string;
    status: string;
    activities: Array<{
      day: number;
      place_id: string;
      name: string;
      category: string;
      destination_name: string;
      start_time: string | null;
      duration_minutes: number | null;
      status: string;
      is_pinned: boolean;
    }>;
  }>;
  destinations: Array<{
    sequence_order: number;
    destination_id: string;
    destination_name: string;
    arrival_date: string;
    departure_date: string;
    stay_days: number;
    allocated_budget_inr: number;
    transport_from_name: string | null;
    transport_mode_in: string | null;
    transport_in: Record<string, unknown>;
    hotel: Record<string, unknown>;
    status: string;
  }>;
  versions: Array<{ version: number; content_hash: string; created_at: string }>;
  replanning_history: Array<{
    id: string;
    scope: string;
    target_day: number | null;
    instruction: string;
    base_version: number;
    proposed_version: number | null;
    status: string;
    booking_conflicts: Array<{ warning: string; category: string; provider: string }>;
    diff_summary: Record<string, unknown>;
    created_at: string;
  }>;
}

export async function getTripProgress(tripId: string): Promise<TripProgressSnapshot> {
  return apiFetch(`/api/v1/trips/${tripId}/progress`, { method: "GET", tripId });
}

export async function updateActivityProgress(
  tripId: string,
  placeId: string,
  payload: {
    status: "NOT_STARTED" | "IN_PROGRESS" | "COMPLETED" | "SKIPPED" | "CANCELLED" | "RESCHEDULED";
    day: number;
    place_name: string;
    is_pinned?: boolean;
  }
): Promise<TripProgressSnapshot> {
  return apiFetch(`/api/v1/trips/${tripId}/activities/${encodeURIComponent(placeId)}/progress`, {
    method: "PATCH",
    tripId,
    body: JSON.stringify(payload),
  });
}

export interface ReplanPreviewResponse {
  replanning_request_id: string;
  status: string;
  base_version: number;
  scope: string;
  diff_summary: {
    added_count: number;
    removed_count: number;
    rescheduled_count: number;
    added: Array<{ day: number; name: string; category: string }>;
    removed: Array<{ day: number; name: string; category: string }>;
    rescheduled: Array<{ name: string; from_day: number; to_day: number }>;
    locked_days_preserved: number[];
    budget_before_inr: number;
    budget_after_inr: number;
    budget_delta_inr: number;
    days_before: number;
    days_after: number;
  };
  booking_conflicts: Array<{
    booking_proposal_id: string;
    category: string;
    provider: string;
    warning: string;
  }>;
}

export async function previewTripReplan(
  tripId: string,
  payload: {
    scope: "remaining_days" | "selected_day" | "remaining_destinations" | "extend_trip" | "shorten_trip";
    instruction: string;
    target_day?: number;
    remaining_budget_inr?: number;
    extend_or_shorten_days?: number;
    skip_destination?: string;
    new_destination?: string;
  }
): Promise<ReplanPreviewResponse> {
  return apiFetch(`/api/v1/trips/${tripId}/replan/preview`, {
    method: "POST",
    tripId,
    body: JSON.stringify(payload),
  });
}

export async function approveTripReplan(tripId: string, requestId: string) {
  return apiFetch<{ status: string; itinerary_version: number }>(
    `/api/v1/trips/${tripId}/replan/${requestId}/approve`,
    { method: "POST", tripId }
  );
}

export async function rejectTripReplan(tripId: string, requestId: string) {
  return apiFetch<{ status: string }>(`/api/v1/trips/${tripId}/replan/${requestId}/reject`, {
    method: "POST",
    tripId,
  });
}

export async function diffItineraryVersions(tripId: string, fromV: number, toV: number) {
  return apiFetch<{
    from_version: number;
    to_version: number;
    added: Array<{ day: number; name: string }>;
    removed: Array<{ day: number; name: string }>;
    rescheduled: Array<{ name: string; from_day: number; to_day: number }>;
    budget_delta_inr: number;
  }>(`/api/v1/trips/${tripId}/versions/diff?from_v=${fromV}&to_v=${toV}`, {
    method: "GET",
    tripId,
  });
}

export async function restoreItineraryVersion(tripId: string, version: number) {
  return apiFetch<{ new_version: number; restored_from_version: number }>(
    `/api/v1/trips/${tripId}/versions/${version}/restore`,
    {
      method: "POST",
      tripId,
      body: JSON.stringify({ reason: "Restored earlier plan from trip screen" }),
    }
  );
}
