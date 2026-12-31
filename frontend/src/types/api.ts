export interface ErrorBody {
  code: string;
  message: string;
  details?: Record<string, unknown> | null;
  request_id?: string | null;
}

export interface HealthResponse {
  status: "ok";
}

export interface ReadyResponse {
  status: "ready";
  database: string;
  checkpointer: string;
}

export type TravelMode = "DRIVE" | "WALK" | "BICYCLE" | "TWO_WHEELER" | "TRANSIT";

export interface TripCreateRequest {
  origin: string;
  destination: string;
  departure_date: string;
  return_date: string;
  travellers: number;
  interests: string[];
  budget: number;
  currency: string;
  travel_mode: TravelMode;
}

export interface TripCreateResponse {
  trip_id: string;
  workflow_id: string;
  status: string;
  workflow_status: string;
  approval_status: string;
  itinerary_version: number;
  content_hash?: string | null;
  proposal?: Record<string, unknown> | null;
  access_token: string;
}

export interface PlannedVisit {
  day: number;
  date: string;
  place_id: string;
  name: string;
  latitude: number;
  longitude: number;
  category: string;
  opening_hours_status: "verified" | "not_verified" | "unavailable";
  source: string;
  estimated_cost?: number | string | null;
  arrival?: string | null;
  departure?: string | null;
  visit_minutes?: number | null;
  duration_estimated?: boolean;
}

export interface RouteLeg {
  origin: { latitude: number; longitude: number };
  destination: { latitude: number; longitude: number };
  travel_mode: TravelMode;
  distance_meters?: number | null;
  duration_seconds?: number | null;
  route_status: "available" | "unavailable" | "provider_error";
  source: string;
  retrieved_at?: string;
}

export interface ItineraryProposal {
  workflow_id: string;
  itinerary_version: number;
  visits: PlannedVisit[];
  estimated_total_cost?: number | string | null;
  budget_fit: "within_budget" | "over_budget" | "unknown";
  assumptions: string[];
  is_mock_data: boolean;
  solver_status?: string | null;
  objective_values?: Record<string, number>;
  routes?: RouteLeg[];
  optimization_warnings?: string[];
  hotel?: { name?: string; latitude?: number; longitude?: number } | null;
}

export interface TripResponse {
  trip_id: string;
  workflow_id: string;
  status: string;
  trip_mode?: string;
  origin: string | null;
  destination: string;
  departure_date: string;
  return_date: string;
  travellers: number;
  budget: number | string;
  currency: string;
  workflow: WorkflowSummary;
}

export interface ItineraryVersionSummary {
  version: number;
  content_hash: string;
  proposal: ItineraryProposal;
}

export interface ItineraryResponse {
  workflow_id: string;
  current_version: number;
  content_hash?: string | null;
  proposal?: ItineraryProposal | null;
  versions: ItineraryVersionSummary[];
}

export interface DecisionRequest {
  itinerary_version: number;
  content_hash: string;
  decision: "approve" | "reject" | "modify";
  feedback: string;
}

export interface DecisionResponse {
  workflow_id: string;
  status: string;
  workflow_status: string;
  approval_status: string;
  itinerary_version: number;
  content_hash?: string | null;
  interrupted: boolean;
  resume_status: "pending" | "resumed" | "error";
}

export interface ConversationMessageOut {
  id: string;
  conversation_id: string;
  role: "user" | "assistant";
  content: string;
  message_type: "text" | "clarification" | "action_suggestion";
  status: "accepted" | "processing" | "completed" | "failed";
  sequence_number: number;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface ConversationResponse {
  conversation_id?: string | null;
  trip_id: string;
  status: string;
  total_messages: number;
  limit: number;
  offset: number;
  messages: ConversationMessageOut[];
  last_message_at?: string | null;
}

export interface ConversationMessageCreateResponse {
  message_id: string;
  conversation_id: string;
  trip_id: string;
  status: "accepted" | "processing" | "completed" | "failed";
  sequence_number: number;
  created_at: string;
  assistant_message_id?: string | null;
}

export interface WorkflowSummary {
  workflow_id: string;
  trip_id: string;
  status: string;
  workflow_status: string;
  approval_status: string;
  itinerary_version: number;
  content_hash?: string | null;
  proposal?: Record<string, unknown> | null;
  final_itinerary?: Record<string, unknown> | null;
  human_feedback: string[];
  interrupted: boolean;
  next_nodes: string[];
}
