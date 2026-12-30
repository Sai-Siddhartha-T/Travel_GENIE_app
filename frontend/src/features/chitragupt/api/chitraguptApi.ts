import { apiFetch } from "../../../api/client";
import type {
  ChitraguptCommandResponse,
  ChitraguptMemorySnapshot,
  ChitraguptSessionResponse,
  ChitraguptToolExecuteResponse,
} from "../types";

export async function createChitraguptSession(payload: {
  trip_id?: string | null;
  language_code: string;
  current_page: string;
  origin?: string;
  destination?: string;
  preferred_voice?: string;
}): Promise<ChitraguptSessionResponse> {
  return apiFetch<ChitraguptSessionResponse>("/api/chitragupt/sessions", {
    method: "POST",
    tripId: payload.trip_id ?? undefined,
    body: JSON.stringify({
      trip_id: payload.trip_id ?? null,
      language_code: payload.language_code,
      current_page: payload.current_page,
      origin: payload.origin,
      destination: payload.destination,
      preferred_voice: payload.preferred_voice,
    }),
  });
}

export async function closeChitraguptSession(
  sessionId: string,
  sessionToken: string
): Promise<void> {
  await apiFetch(`/api/chitragupt/sessions/${sessionId}/close`, {
    method: "POST",
    headers: { "X-Chitragupt-Session-Token": sessionToken },
  });
}

export async function executeChitraguptTool(
  sessionToken: string,
  payload: {
    session_id: string;
    tool_call_id: string;
    tool_name: string;
    arguments: Record<string, unknown>;
    trip_id?: string | null;
    idempotency_key?: string;
  }
): Promise<ChitraguptToolExecuteResponse> {
  return apiFetch<ChitraguptToolExecuteResponse>("/api/chitragupt/tools/execute", {
    method: "POST",
    tripId: payload.trip_id ?? undefined,
    headers: { "X-Chitragupt-Session-Token": sessionToken },
    body: JSON.stringify(payload),
  });
}

export async function confirmChitraguptAction(
  sessionToken: string,
  payload: {
    session_id: string;
    audit_id: string;
    confirmation_token: string;
    action: "confirm" | "cancel";
    trip_id?: string | null;
  }
): Promise<ChitraguptToolExecuteResponse> {
  return apiFetch<ChitraguptToolExecuteResponse>("/api/chitragupt/confirm", {
    method: "POST",
    tripId: payload.trip_id ?? undefined,
    headers: { "X-Chitragupt-Session-Token": sessionToken },
    body: JSON.stringify(payload),
  });
}

export async function syncChitraguptTranscript(
  sessionToken: string,
  payload: {
    session_id: string;
    trip_id: string;
    role: "user" | "assistant";
    content: string;
    source: "voice" | "text";
    language_code?: string;
    idempotency_key: string;
  }
): Promise<void> {
  await apiFetch("/api/chitragupt/transcript", {
    method: "POST",
    tripId: payload.trip_id,
    headers: { "X-Chitragupt-Session-Token": sessionToken },
    body: JSON.stringify(payload),
  });
}

export async function executeChitraguptCommand(
  payload: {
    text: string;
    session_id?: string | null;
    trip_id?: string | null;
    current_page: string;
    language_code: string;
    origin?: string;
    destination?: string;
    source?: "text" | "voice";
  },
  sessionToken?: string | null
): Promise<ChitraguptCommandResponse> {
  const headers: Record<string, string> = {};
  if (sessionToken) {
    headers["X-Chitragupt-Session-Token"] = sessionToken;
  }
  return apiFetch<ChitraguptCommandResponse>("/api/chitragupt/command", {
    method: "POST",
    tripId: payload.trip_id ?? undefined,
    headers,
    body: JSON.stringify({
      text: payload.text,
      session_id: payload.session_id ?? null,
      trip_id: payload.trip_id ?? null,
      current_page: payload.current_page,
      language_code: payload.language_code,
      origin: payload.origin,
      destination: payload.destination,
      source: payload.source ?? "text",
    }),
  });
}

export async function getChitraguptMemory(query = "", limit = 20): Promise<ChitraguptMemorySnapshot> {
  const qs = new URLSearchParams({ query, limit: String(limit) }).toString();
  return apiFetch<ChitraguptMemorySnapshot>(`/api/chitragupt/memory?${qs}`);
}
