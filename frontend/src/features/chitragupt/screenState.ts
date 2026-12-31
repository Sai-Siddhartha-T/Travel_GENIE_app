/**
 * Structured, PII-redacted Live Screen State & Post-Action Verification helpers
 * for GENIE — CHITRAGUPT.
 *
 * Strictly NO screenshots, NO OS permissions, NO sensitive PII/cards/secrets.
 */

export interface LiveScreenState {
  page: "discover" | "plan" | "itinerary" | "mobility" | "routes" | "assistant" | "approvals" | "other";
  route: string;
  language_code: string;
  planning_mode?: "city_to_city" | "within_city" | "multi_destination";
  origin?: string | null;
  destination?: string | null;
  multi_city_stops?: Array<{ destination: string; stay_days?: number; id?: string }>;
  wizard_step?: number | null;
  wizard_step_label?: string | null;
  visible_dates?: { departure_date?: string; return_date?: string };
  travellers?: number | null;
  intercity_mode?: string | null;
  visible_budgets?: {
    travel_budget?: number;
    hotel_budget?: number;
    food_budget?: number;
    misc_budget?: number;
    total_budget?: number;
  };
  selected_option_ids?: Record<string, string | string[] | null>;
  drawer_open?: boolean;
  search_query?: string;
  active_trip_id?: string | null;
  selected_day?: number | null;
  selected_place_id?: string | null;
  replan_form_open?: boolean;
  history_open?: boolean;
  ola_state?: {
    pickup_name?: string;
    drop_name?: string;
    category?: string;
    when?: string;
  };
  filled_field_names?: string[];
  updated_at?: number;
}

const SENSITIVE_KEY_RE =
  /(id_?number|aadhaar|passport|pan\b|card_?number|cvv|cvc|expiry|password|secret|token|api_?key|authorization|bearer|phone|mobile|contact_?number|email|otp|upi|account_?number|ifsc|razorpay_?signature)/i;

export function sanitizeScreenState(raw: Record<string, unknown> | null | undefined): Record<string, unknown> {
  if (!raw || typeof raw !== "object") return {};
  const out: Record<string, unknown> = {};
  for (const [key, val] of Object.entries(raw)) {
    if (SENSITIVE_KEY_RE.test(key)) continue;
    if (val === undefined) continue;
    if (val === null || typeof val === "boolean" || typeof val === "number") {
      out[key] = val;
    } else if (typeof val === "string") {
      out[key] = val.slice(0, 240);
    } else if (Array.isArray(val)) {
      out[key] = val.slice(0, 40).map((item) =>
        item && typeof item === "object"
          ? sanitizeScreenState(item as Record<string, unknown>)
          : typeof item === "string"
            ? item.slice(0, 160)
            : item
      );
    } else if (typeof val === "object") {
      out[key] = sanitizeScreenState(val as Record<string, unknown>);
    }
  }
  return out;
}

export function derivePageName(pathname: string): LiveScreenState["page"] {
  if (pathname === "/" || pathname === "") return "discover";
  if (pathname.startsWith("/plan")) return "plan";
  if (/^\/trips\/[^/]+\/mobility/.test(pathname)) return "mobility";
  if (/^\/trips\/[^/]+\/routes/.test(pathname)) return "routes";
  if (/^\/trips\/[^/]+\/assistant/.test(pathname)) return "assistant";
  if (/^\/trips\/[^/]+\/approvals/.test(pathname)) return "approvals";
  if (/^\/trips\/[^/]+/.test(pathname)) return "itinerary";
  return "other";
}

export function verifyExpectedScreenState(
  actual: LiveScreenState,
  expected?: Record<string, unknown> | null
): { ui_verified: boolean; ui_mismatch: string[] } {
  if (!expected || Object.keys(expected).length === 0) {
    return { ui_verified: true, ui_mismatch: [] };
  }
  const mismatches: string[] = [];
  const ciEq = (a: unknown, b: unknown) =>
    String(a ?? "").trim().toLowerCase() === String(b ?? "").trim().toLowerCase();

  for (const [k, expVal] of Object.entries(expected)) {
    if (expVal === undefined || expVal === null) continue;
    if (k === "page") {
      if (!ciEq(actual.page, expVal)) {
        mismatches.push(`page expected '${expVal}' but got '${actual.page}'`);
      }
    } else if (k === "origin") {
      if (!ciEq(actual.origin, expVal)) {
        mismatches.push(`origin expected '${expVal}' but got '${actual.origin ?? "unset"}'`);
      }
    } else if (k === "destination") {
      if (!ciEq(actual.destination, expVal)) {
        mismatches.push(`destination expected '${expVal}' but got '${actual.destination ?? "unset"}'`);
      }
    } else if (k === "planning_mode") {
      if (!ciEq(actual.planning_mode, expVal)) {
        mismatches.push(`planning_mode expected '${expVal}' but got '${actual.planning_mode ?? "unset"}'`);
      }
    } else if (k === "multi_city_count") {
      const cnt = actual.multi_city_stops?.length ?? 0;
      if (cnt !== Number(expVal)) {
        mismatches.push(`multi_city_count expected ${expVal} but got ${cnt}`);
      }
    } else if (k === "language_code") {
      if (!ciEq(actual.language_code, expVal)) {
        mismatches.push(`language_code expected '${expVal}' but got '${actual.language_code}'`);
      }
    } else if (k === "wizard_step") {
      if (actual.wizard_step != null && Number(actual.wizard_step) !== Number(expVal)) {
        mismatches.push(`wizard_step expected ${expVal} but got ${actual.wizard_step}`);
      }
    } else if (k === "travellers") {
      if (actual.travellers != null && Number(actual.travellers) !== Number(expVal)) {
        mismatches.push(`travellers expected ${expVal} but got ${actual.travellers}`);
      }
    } else if (k === "intercity_mode") {
      if (!ciEq(actual.intercity_mode, expVal)) {
        mismatches.push(`intercity_mode expected '${expVal}' but got '${actual.intercity_mode ?? "unset"}'`);
      }
    } else if (k === "selected_day") {
      if (Number(actual.selected_day) !== Number(expVal)) {
        mismatches.push(`selected_day expected ${expVal} but got ${actual.selected_day ?? "unset"}`);
      }
    } else if (k === "drawer_open") {
      if (Boolean(actual.drawer_open) !== Boolean(expVal)) {
        mismatches.push(`drawer_open expected ${String(expVal)} but got ${String(actual.drawer_open)}`);
      }
    } else if (k === "replan_form_open") {
      if (Boolean(actual.replan_form_open) !== Boolean(expVal)) {
        mismatches.push(`replan_form_open expected ${String(expVal)} but got ${String(actual.replan_form_open)}`);
      }
    }
  }
  return { ui_verified: mismatches.length === 0, ui_mismatch: mismatches };
}

/** Canonical city matcher covering all 50 Indian cities plus common aliases/keywords. */
export function resolveFrontendCity<
  T extends { id: string; name: string; keywords?: string[] }
>(cities: readonly T[], raw: string | null | undefined): T | undefined {
  if (!raw) return undefined;
  const q = raw.trim().toLowerCase();
  if (!q) return undefined;
  const extraAliases: Record<string, string> = {
    mysuru: "mysore",
    bangalore: "bengaluru",
    puducherry: "pondicherry",
    bombay: "mumbai",
    calcutta: "kolkata",
    madras: "chennai",
    cochin: "kochi",
    alleppey: "alappuzha",
    trivandrum: "thiruvananthapuram",
    calicut: "kozhikode",
    vizag: "visakhapatnam",
    benares: "varanasi",
    banaras: "varanasi",
    kashi: "varanasi",
    allahabad: "prayagraj",
    aurangabad: "chhatrapati-sambhajinagar",
    sambhajinagar: "chhatrapati-sambhajinagar",
    panjim: "goa",
    panaji: "goa",
    baroda: "vadodara",
    simla: "shimla",
    poona: "pune",
  };
  const alt = extraAliases[q] ?? q;
  return (
    cities.find(
      (c) =>
        c.id.toLowerCase() === q ||
        c.name.toLowerCase() === q ||
        c.id.toLowerCase() === alt ||
        c.name.toLowerCase() === alt
    ) ??
    cities.find(
      (c) =>
        c.name.toLowerCase().includes(q) ||
        q.includes(c.name.toLowerCase()) ||
        (c.keywords ?? []).some((kw) => kw.toLowerCase() === q)
    )
  );
}
