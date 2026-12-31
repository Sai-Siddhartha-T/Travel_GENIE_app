export type ChitraguptState =
  | "disconnected"
  | "connecting"
  | "listening"
  | "processing"
  | "speaking"
  | "executing_task"
  | "waiting_confirmation"
  | "interrupted"
  | "reconnecting"
  | "error";

export interface ChitraguptTranscriptItem {
  id: string;
  role: "user" | "assistant";
  content: string;
  source: "voice" | "text";
  timestamp: string;
}

export interface ChitraguptToolActivity {
  id: string;
  toolName: string;
  status: "running" | "succeeded" | "failed" | "awaiting_confirmation" | "blocked";
  summary: string;
  timestamp: string;
}

export interface ChitraguptPendingConfirmation {
  auditId: string;
  toolCallId: string;
  toolName: string;
  prompt: string;
  summary: Record<string, unknown>;
  confirmationToken: string;
}

export interface ChitraguptPlanDraft {
  step?: number;
  origin?: string;
  destination?: string;
  departure_date?: string;
  return_date?: string;
  travellers?: number;
  total_budget_inr?: number;
  travel_budget?: number;
  hotel_budget?: number;
  food_budget?: number;
  misc_budget?: number;
  intercity_mode?: "FLIGHT" | "RAIL" | "BUS" | "DRIVE";
  interests?: string[];
  constraints?: string[];
  selected_food_ids?: string[];
  selected_food_items?: Array<{
    id: string;
    name: string;
    category: string;
    rating: number;
    daily_est_inr: number;
  }>;
  day_places?: Record<string, string[]>;
  selected_transport?: Record<string, unknown>;
  selected_hotel?: Record<string, unknown>;
  nights?: number;
  duration_days?: number;
  active_checkpoint?: string;
  next_checkpoint?: string;
  transport_strategy?: string;
  hotel_strategy?: string;
  missing_fields?: string[];
  ready_to_launch?: boolean;
  launched_trip_id?: string;
  proposal_id?: string;
  _rev?: number;
}

export interface ChitraguptOlaRidePayload {
  pickup_name?: string;
  drop_name?: string;
  category?: string;
  when?: "now" | "later" | string;
  booking_url?: string;
  confirmed?: boolean;
  focus?: boolean;
}

export interface ChitraguptUIAction {
  type:
    | "none"
    | "navigate"
    | "invalidate_queries"
    | "open_confirmation"
    | "highlight_day"
    | "highlight_place"
    | "bind_trip"
    | "update_plan_draft"
    | "select_discover_cities"
    | "trigger_auto_fill_places"
    | "download_plan"
    | "set_ola_ride"
    | "open_ola_url"
    | "set_planning_mode"
    | "set_multi_city_stops"
    | "set_language"
    | "select_ui_option"
    | "patch_screen_form"
    | "trigger_ui_control";
  path?: string | null;
  query_keys?: string[];
  trip_id?: string | null;
  trip_access_token?: string | null;
  day?: number | null;
  place_id?: string | null;
  origin?: string | null;
  destination?: string | null;
  auto_launch?: boolean;
  plan_draft?: ChitraguptPlanDraft | null;
  ola_ride?: ChitraguptOlaRidePayload | null;
  payload?: Record<string, unknown> | null;
  expected_screen_state?: Record<string, unknown> | null;
}

export interface ChitraguptSessionResponse {
  session_id: string;
  interaction_id: string | null;
  client_token: string | null;
  expires_at: string | null;
  model: string;
  voice: string;
  language_code: string;
  session_access_token: string;
  tools_count: number;
  live_supported: boolean;
  degraded_reason: string | null;
  thinking_level?: string;
  task_type?: string;
  trip_id: string | null;
  conversation_id: string | null;
}

export interface ChitraguptToolExecuteResponse {
  audit_id: string;
  tool_call_id: string;
  tool_name: string;
  status: "succeeded" | "failed" | "awaiting_confirmation" | "blocked";
  requires_confirmation: boolean;
  confirmation_prompt?: string | null;
  confirmation_summary?: Record<string, unknown> | null;
  confirmation_token?: string | null;
  ui_action: ChitraguptUIAction;
  result: Record<string, unknown>;
  error?: string | null;
}

export interface ChitraguptEmotionInfo {
  label: "frustrated" | "hurried" | "uncertain" | "excited" | "calm" | "neutral" | string;
  urgency: "low" | "normal" | "high" | string;
  signals?: string[];
  style_directive?: string;
}

export interface ChitraguptExecutedToolItem {
  audit_id: string;
  tool_name: string;
  status: string;
  summary: string;
  result: Record<string, unknown>;
}

export interface ChitraguptThinkingInfo {
  thinking_level: "minimal" | "low" | "medium" | "high" | string;
  task_type: string;
  ui_label: string;
  status: "processing" | "completed" | string;
}

export interface ChitraguptCommandResponse {
  session_id: string;
  session_access_token: string;
  reply: string;
  engine: "gemini_agentic" | "fallback_planner";
  brain_provider?: string | null;
  emotion: ChitraguptEmotionInfo;
  thinking?: ChitraguptThinkingInfo | null;
  recalled_memories_count: number;
  saved_memory_keys: string[];
  executed_tools: ChitraguptExecutedToolItem[];
  ui_actions: ChitraguptUIAction[];
  pending_confirmation: ChitraguptPendingConfirmation | null;
  plan_draft?: ChitraguptPlanDraft | null;
  trip_id: string | null;
  screen_state_summary?: Record<string, unknown> | null;
}

export interface ChitraguptMemorySnapshot {
  memories: Array<{
    id: string;
    memory_type: string;
    memory_key: string;
    content: string;
    confidence: number;
    score?: number;
    source: string;
    updated_at: string;
  }>;
  behavior: {
    total_recent_events: number;
    emotion_distribution: Record<string, number>;
    frequent_tools: Array<[string, number]>;
  };
  past_bookings: {
    past_trips: Array<Record<string, unknown>>;
    booking_proposals: Array<Record<string, unknown>>;
    confirmed_records: Array<Record<string, unknown>>;
    catalog_tickets: Array<Record<string, unknown>>;
  };
}

export const LANGUAGE_TO_BCP47: Record<string, string> = {
  en: "en-IN",
  hi: "hi-IN",
  te: "te-IN",
  ta: "ta-IN",
  mr: "mr-IN",
  kn: "kn-IN",
  ml: "ml-IN",
  bn: "bn-IN",
  or: "or-IN",
  ur: "ur-PK",
  bho: "bho-IN",
  kok: "kok-IN",
};
