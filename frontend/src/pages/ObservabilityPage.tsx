import { useQuery } from "@tanstack/react-query";
import { Activity, Cpu, Lock, RefreshCw, Shield, Terminal, Wifi } from "lucide-react";
import { useMemo, useState } from "react";

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000").replace(/\/+$/, "");

interface StackStatus {
  otel: { enabled: boolean; configured: boolean; service_name: string; otlp_endpoint_configured: boolean; buffered_spans: number; pii_redaction: string };
  langsmith: { installed: boolean; enabled: boolean; project: string };
  langfuse: { installed: boolean; enabled: boolean; keys_configured: boolean; host: string };
  a2a: { enabled: boolean; agent_card_url: string; tasks_url: string; api_key_configured: boolean };
  mcp: { discovery_server: string; companion_app: string };
  sandbox: { provider: string; configured: boolean; isolation?: string; secrets_injected?: boolean };
  browser: { provider: string; configured: boolean; mode?: string };
  durable_events: { backend: string; migration: string };
}

interface TraceSpan {
  trace_id: string;
  span_id: string;
  name: string;
  status: string;
  duration_ms: number;
  started_at: string;
  attributes: Record<string, unknown>;
}

interface PolicyRow {
  name: string;
  category: string;
  risk_tier: "read" | "write" | "financial";
  idempotent: boolean;
  requires_confirmation: boolean;
  required_scopes: string[];
  injects_secrets: string[];
  a2a_allowed: boolean;
}

interface PoliciesResponse {
  summary: { total: number; read: number; write: number; financial: number; requires_confirmation: number; a2a_allowed: number };
  policies: PolicyRow[];
}

async function fetchJson<T>(path: string): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`);
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return (await res.json()) as T;
}

function StatusBadge({ ok, label }: Readonly<{ ok: boolean; label: string }>) {
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-bold ${
        ok
          ? "border-emerald-700/30 bg-emerald-500/15 text-emerald-950"
          : "border-amber-700/30 bg-amber-500/15 text-amber-950"
      }`}
    >
      {label}
    </span>
  );
}

export function ObservabilityPage() {
  const [riskFilter, setRiskFilter] = useState<"all" | "read" | "write" | "financial">("all");
  const [search, setSearch] = useState("");

  const statusQuery = useQuery({
    queryKey: ["obs-status"],
    queryFn: () => fetchJson<StackStatus>("/api/v1/observability/status"),
    refetchInterval: 10000,
  });

  const tracesQuery = useQuery({
    queryKey: ["obs-traces"],
    queryFn: () => fetchJson<{ count: number; traces: TraceSpan[] }>("/api/v1/observability/traces?limit=40"),
    refetchInterval: 5000,
  });

  const policiesQuery = useQuery({
    queryKey: ["obs-policies"],
    queryFn: () => fetchJson<PoliciesResponse>("/api/v1/observability/policies"),
    staleTime: 60000,
  });

  const filteredPolicies = useMemo(() => {
    const q = search.trim().toLowerCase();
    return (policiesQuery.data?.policies ?? []).filter((p) => {
      if (riskFilter !== "all" && p.risk_tier !== riskFilter) return false;
      if (q && !p.name.toLowerCase().includes(q) && !p.category.toLowerCase().includes(q)) return false;
      return true;
    });
  }, [policiesQuery.data, riskFilter, search]);

  const s = statusQuery.data;

  return (
    <div className="mx-auto max-w-7xl space-y-6 px-4 py-8 text-slate-950 sm:px-6 lg:px-8">
      <div className="tg-glass-card flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-white/60 bg-white/75 p-5 shadow-lg backdrop-blur-md">
        <div>
          <p className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-emerald-900">
            <Activity className="h-3.5 w-3.5" />
            Agentic Runtime Governance
          </p>
          <h1 className="font-display text-2xl font-bold text-slate-950 sm:text-3xl">
            Observability, Interoperability &amp; Policy
          </h1>
          <p className="mt-1 text-sm text-slate-700">
            Live OpenTelemetry spans, A2A / MCP readiness, sandbox &amp; browser boundaries, and unified RBAC/HITL tool policies.
          </p>
        </div>
        <button
          type="button"
          onClick={() => {
            void statusQuery.refetch();
            void tracesQuery.refetch();
            void policiesQuery.refetch();
          }}
          className="inline-flex items-center gap-2 rounded-xl border border-slate-900/15 bg-white/80 px-4 py-2 text-xs font-bold text-slate-900 hover:bg-white"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh
        </button>
      </div>

      {statusQuery.isError && (
        <div className="rounded-xl border border-rose-400/50 bg-rose-50/90 p-4 text-sm text-rose-900">
          Unable to load observability status from backend ({API_BASE}).
        </div>
      )}

      {s && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="tg-glass-card rounded-2xl border border-white/60 bg-white/75 p-4 backdrop-blur-md">
            <div className="flex items-center justify-between">
              <span className="inline-flex items-center gap-1.5 text-xs font-bold text-slate-700"><Wifi className="h-3.5 w-3.5 text-emerald-800" /> A2A Protocol</span>
              <StatusBadge ok={s.a2a.enabled} label={s.a2a.enabled ? "Active" : "Off"} />
            </div>
            <p className="mt-2 font-mono text-xs text-slate-800">{s.a2a.agent_card_url}</p>
            <p className="mt-1 text-xs text-slate-600">API key: {s.a2a.api_key_configured ? "Configured" : "Dev open / Prod fail-closed"}</p>
          </div>

          <div className="tg-glass-card rounded-2xl border border-white/60 bg-white/75 p-4 backdrop-blur-md">
            <div className="flex items-center justify-between">
              <span className="inline-flex items-center gap-1.5 text-xs font-bold text-slate-700"><Activity className="h-3.5 w-3.5 text-emerald-800" /> OpenTelemetry</span>
              <StatusBadge ok={s.otel.configured} label={`${s.otel.buffered_spans} spans`} />
            </div>
            <p className="mt-2 font-mono text-xs text-slate-800">{s.otel.service_name}</p>
            <p className="mt-1 text-xs text-slate-600">PII redaction: {s.otel.pii_redaction}</p>
          </div>

          <div className="tg-glass-card rounded-2xl border border-white/60 bg-white/75 p-4 backdrop-blur-md">
            <div className="flex items-center justify-between">
              <span className="inline-flex items-center gap-1.5 text-xs font-bold text-slate-700"><Terminal className="h-3.5 w-3.5 text-emerald-800" /> Sandbox &amp; Browser</span>
              <StatusBadge ok={s.sandbox.configured} label={s.sandbox.provider} />
            </div>
            <p className="mt-2 font-mono text-xs text-slate-800">browser: {s.browser.provider}</p>
            <p className="mt-1 text-xs text-slate-600">Host secrets injected: {s.sandbox.secrets_injected ? "Yes" : "No"}</p>
          </div>

          <div className="tg-glass-card rounded-2xl border border-white/60 bg-white/75 p-4 backdrop-blur-md">
            <div className="flex items-center justify-between">
              <span className="inline-flex items-center gap-1.5 text-xs font-bold text-slate-700"><Cpu className="h-3.5 w-3.5 text-emerald-800" /> Evals &amp; Tracing</span>
              <StatusBadge ok={s.langsmith.enabled || s.langfuse.enabled} label={s.langsmith.enabled ? "LangSmith" : s.langfuse.enabled ? "Langfuse" : "OTel Local"} />
            </div>
            <p className="mt-2 text-xs text-slate-700">LangSmith: {s.langsmith.installed ? "installed" : "absent"} · Langfuse: {s.langfuse.installed ? "installed" : "absent"}</p>
            <p className="mt-1 font-mono text-[11px] text-slate-600">{s.durable_events.backend}</p>
          </div>
        </div>
      )}

      <div className="tg-glass-card rounded-2xl border border-white/60 bg-white/75 p-5 shadow-md backdrop-blur-md">
        <div className="flex flex-wrap items-center justify-between gap-2 pb-3">
          <h2 className="inline-flex items-center gap-2 font-display text-lg font-bold text-slate-950">
            <Shield className="h-4 w-4 text-emerald-800" />
            Unified Tool Policy Matrix ({policiesQuery.data?.summary.total ?? 0})
          </h2>
          {policiesQuery.data && (
            <div className="flex flex-wrap gap-2 text-[11px] font-bold text-slate-700">
              <span>Read: {policiesQuery.data.summary.read}</span>
              <span>Write: {policiesQuery.data.summary.write}</span>
              <span className="text-rose-800">Financial: {policiesQuery.data.summary.financial}</span>
              <span className="text-amber-800">HITL: {policiesQuery.data.summary.requires_confirmation}</span>
              <span className="text-emerald-800">A2A: {policiesQuery.data.summary.a2a_allowed}</span>
            </div>
          )}
        </div>

        <div className="mb-3 flex flex-wrap items-center gap-2">
          <input
            id="obs-policy-search"
            name="policy-search"
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter tools by name or category..."
            className="w-full max-w-xs rounded-lg border border-slate-900/15 bg-white/90 px-3 py-1.5 text-xs font-medium text-slate-900 focus:border-emerald-700 focus:outline-none"
          />
          {(["all", "read", "write", "financial"] as const).map((tier) => (
            <button
              key={tier}
              type="button"
              onClick={() => setRiskFilter(tier)}
              className={`rounded-full px-3 py-1 text-xs font-bold capitalize transition-colors ${
                riskFilter === tier
                  ? "bg-emerald-900 text-white"
                  : "border border-slate-900/15 bg-white/80 text-slate-800 hover:bg-white"
              }`}
            >
              {tier}
            </button>
          ))}
        </div>

        <div className="max-h-72 overflow-auto rounded-xl border border-slate-900/10 bg-white/70">
          <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
            <thead className="sticky top-0 bg-slate-100/95 font-bold text-slate-800">
              <tr>
                <th className="px-3 py-2">Tool</th>
                <th className="px-3 py-2">Category</th>
                <th className="px-3 py-2">Risk</th>
                <th className="px-3 py-2">HITL</th>
                <th className="px-3 py-2">A2A</th>
                <th className="px-3 py-2">Scopes</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 font-mono text-[11px] text-slate-800">
              {filteredPolicies.map((p) => (
                <tr key={p.name} className="hover:bg-emerald-50/40">
                  <td className="px-3 py-1.5 font-semibold text-slate-950">{p.name}</td>
                  <td className="px-3 py-1.5">{p.category}</td>
                  <td className="px-3 py-1.5">
                    <span className={`rounded px-1.5 py-0.5 font-bold ${p.risk_tier === "financial" ? "bg-rose-100 text-rose-900" : p.risk_tier === "write" ? "bg-amber-100 text-amber-900" : "bg-emerald-100 text-emerald-900"}`}>
                      {p.risk_tier}
                    </span>
                  </td>
                  <td className="px-3 py-1.5">{p.requires_confirmation ? <Lock className="inline h-3.5 w-3.5 text-amber-700" /> : "—"}</td>
                  <td className="px-3 py-1.5">{p.a2a_allowed ? "Yes" : "No"}</td>
                  <td className="px-3 py-1.5 text-slate-600">{p.required_scopes.join(", ")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="tg-glass-card rounded-2xl border border-white/60 bg-white/75 p-5 shadow-md backdrop-blur-md">
        <h2 className="mb-3 font-display text-lg font-bold text-slate-950">
          Recent OpenTelemetry Spans (PII-Redacted · {tracesQuery.data?.count ?? 0})
        </h2>
        <div className="max-h-64 overflow-auto rounded-xl border border-slate-900/10 bg-white/70">
          <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
            <thead className="sticky top-0 bg-slate-100/95 font-bold text-slate-800">
              <tr>
                <th className="px-3 py-2">Span</th>
                <th className="px-3 py-2">Status</th>
                <th className="px-3 py-2">Duration</th>
                <th className="px-3 py-2">Attributes</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 font-mono text-[11px] text-slate-800">
              {(tracesQuery.data?.traces ?? []).length === 0 ? (
                <tr>
                  <td colSpan={4} className="px-3 py-4 text-center font-sans text-slate-600">
                    No spans recorded yet. Trigger a CHITRAGUPT tool or A2A task to inspect live traces.
                  </td>
                </tr>
              ) : (
                (tracesQuery.data?.traces ?? []).map((tr) => (
                  <tr key={tr.span_id}>
                    <td className="px-3 py-1.5 font-semibold text-slate-950">{tr.name}</td>
                    <td className="px-3 py-1.5">{tr.status}</td>
                    <td className="px-3 py-1.5">{tr.duration_ms} ms</td>
                    <td className="max-w-md truncate px-3 py-1.5 text-slate-600">{JSON.stringify(tr.attributes)}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

export default ObservabilityPage;
