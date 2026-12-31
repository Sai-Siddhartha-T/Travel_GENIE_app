import { apiFetch, getTripToken } from "../../../api/client";
import type {
  ChitraguptCommandResponse,
  ChitraguptExecutedToolItem,
  ChitraguptMemorySnapshot,
  ChitraguptSessionResponse,
  ChitraguptToolExecuteResponse,
  ChitraguptUIAction,
} from "../types";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "";

export async function createChitraguptSession(payload: {
  trip_id?: string | null;
  language_code: string;
  current_page: string;
  origin?: string;
  destination?: string;
  preferred_voice?: string;
  screen_state?: Record<string, unknown>;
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
      screen_state: payload.screen_state ?? null,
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
    screen_state?: Record<string, unknown>;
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
    screen_state?: Record<string, unknown>;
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
      screen_state: payload.screen_state ?? null,
    }),
  });
}

export async function getChitraguptMemory(
  query = "",
  limit = 20,
  opts?: { sessionToken?: string | null; tripId?: string | null }
): Promise<ChitraguptMemorySnapshot> {
  const params = new URLSearchParams({ query, limit: String(limit) });
  if (opts?.tripId) params.set("trip_id", opts.tripId);
  const headers: Record<string, string> = {};
  if (opts?.sessionToken) headers["X-Chitragupt-Session-Token"] = opts.sessionToken;
  return apiFetch<ChitraguptMemorySnapshot>(`/api/chitragupt/memory?${params.toString()}`, {
    tripId: opts?.tripId ?? undefined,
    headers,
  });
}

export interface ChitraguptStreamCallbacks {
  onStage?: (stage: { stage: string; label: string }) => void;
  onTool?: (tool: ChitraguptExecutedToolItem) => void;
  onUIAction?: (action: ChitraguptUIAction) => void;
}

export async function streamChitraguptCommand(
  payload: {
    text: string;
    session_id?: string | null;
    trip_id?: string | null;
    current_page: string;
    language_code: string;
    origin?: string;
    destination?: string;
    source?: "text" | "voice";
    screen_state?: Record<string, unknown>;
  },
  sessionToken: string | null,
  callbacks: ChitraguptStreamCallbacks = {}
): Promise<ChitraguptCommandResponse> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (sessionToken) headers["X-Chitragupt-Session-Token"] = sessionToken;
  if (payload.trip_id) {
    const tripTok = getTripToken(payload.trip_id);
    if (tripTok) headers["X-Trip-Access-Token"] = tripTok;
  }

  const res = await fetch(`${API_BASE}/api/chitragupt/command/stream`, {
    method: "POST",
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
      screen_state: payload.screen_state ?? null,
    }),
  });
  if (!res.ok || !res.body) {
    throw new Error(`Stream unavailable (${res.status})`);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let finalResult: ChitraguptCommandResponse | null = null;
  let streamError: string | null = null;

  const processBlock = (block: string) => {
    let eventName = "message";
    const dataLines: string[] = [];
    for (const rawLine of block.split("\n")) {
      const line = rawLine.trimEnd();
      if (line.startsWith("event:")) {
        eventName = line.slice(6).trim();
      } else if (line.startsWith("data:")) {
        dataLines.push(line.slice(5).trim());
      }
    }
    if (dataLines.length === 0) return;
    const parsed = JSON.parse(dataLines.join("\n"));
    if (eventName === "stage") callbacks.onStage?.(parsed);
    else if (eventName === "tool") callbacks.onTool?.(parsed);
    else if (eventName === "ui_action") callbacks.onUIAction?.(parsed);
    else if (eventName === "final") finalResult = parsed as ChitraguptCommandResponse;
    else if (eventName === "error") streamError = String(parsed?.message ?? "Stream error");
  };

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const parts = buffer.split("\n\n");
    buffer = parts.pop() ?? "";
    for (const part of parts) {
      if (part.trim()) processBlock(part);
    }
  }
  if (buffer.trim()) processBlock(buffer);
  if (streamError) throw new Error(streamError);
  if (!finalResult) throw new Error("Command stream ended without final response.");
  return finalResult;
}
