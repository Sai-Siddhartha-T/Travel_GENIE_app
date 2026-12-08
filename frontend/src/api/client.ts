import type { ErrorBody } from "../types/api";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "";

export class ApiError extends Error {
  status: number;
  body?: ErrorBody;

  constructor(status: number, message: string, body?: ErrorBody) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.body = body;
  }
}

export function getTripToken(tripId: string): string | null {
  return (
    sessionStorage.getItem(`tg_token_${tripId}`) ??
    localStorage.getItem(`tg_token_${tripId}`)
  );
}

export function setTripToken(tripId: string, token: string): void {
  sessionStorage.setItem(`tg_token_${tripId}`, token);
  localStorage.setItem(`tg_token_${tripId}`, token);
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit & { tripId?: string } = {}
): Promise<T> {
  const { tripId, headers: customHeaders, ...rest } = options;
  const headers = new Headers(customHeaders);
  if (!headers.has("Content-Type") && rest.body) {
    headers.set("Content-Type", "application/json");
  }
  if (tripId) {
    const token = getTripToken(tripId);
    if (token) {
      headers.set("X-Trip-Access-Token", token);
    }
  }

  const res = await fetch(`${API_BASE}${path}`, { ...rest, headers });
  if (!res.ok) {
    let body: ErrorBody | undefined;
    try {
      const payload = await res.json();
      body = payload?.error ?? payload;
    } catch {
      body = undefined;
    }
    throw new ApiError(res.status, body?.message ?? res.statusText, body);
  }
  return (await res.json()) as T;
}
