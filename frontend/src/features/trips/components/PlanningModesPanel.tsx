import { useMutation, useQuery } from "@tanstack/react-query";
import {
  ArrowDown,
  ArrowRight,
  ArrowUp,
  Calendar,
  Compass,
  GripVertical,
  MapPin,
  Plus,
  Route,
  Trash2,
  Users,
  Wallet,
} from "lucide-react";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  createMultiDestinationTrip,
  createWithinCityTrip,
  listAllDestinations,
  type MultiStopInput,
} from "../../../api/platform";
import { Button } from "../../../components/ui/Button";
import { useChitragupt } from "../../chitragupt/ChitraguptProvider";

export type PlanningMode = "within_city" | "multi_destination" | "city_to_city";

const QUICK_INTERESTS = ["Heritage", "Nature", "Food", "Beaches", "Spiritual", "Culture", "Mountains", "Adventure"];

function addDaysIso(baseIso: string, delta: number): string {
  const parts = baseIso.split("-").map(Number);
  const y = parts[0] || 2027;
  const m = (parts[1] || 1) - 1;
  const d = parts[2] || 1;
  const dt = new Date(Date.UTC(y, m, d + delta));
  return dt.toISOString().slice(0, 10);
}

export function PlanningModeSwitcher({
  mode,
  onChange,
}: {
  mode: PlanningMode;
  onChange: (next: PlanningMode) => void;
}) {
  const options: Array<{ id: PlanningMode; label: string; hint: string; icon: typeof Compass }> = [
    { id: "within_city", label: "Explore One City", hint: "No starting city needed", icon: MapPin },
    { id: "multi_destination", label: "Multi-City Trip", hint: "Visit 2 to 10 places in order", icon: Route },
    { id: "city_to_city", label: "City to City", hint: "Round or one-way trip", icon: Compass },
  ];
  return (
    <div className="tg-glass-card mx-auto grid max-w-3xl grid-cols-1 gap-2 rounded-2xl border border-white/60 p-2 sm:grid-cols-3">
      {options.map((opt) => {
        const Icon = opt.icon;
        const active = mode === opt.id;
        return (
          <button
            key={opt.id}
            type="button"
            onClick={() => onChange(opt.id)}
            className={`flex items-center gap-2.5 rounded-xl px-3.5 py-2.5 text-left transition-all ${
              active
                ? "bg-emerald-900 text-white shadow-md"
                : "bg-white/20 text-slate-950 hover:bg-white/40"
            }`}
          >
            <Icon className={`h-4 w-4 shrink-0 ${active ? "text-emerald-200" : "text-emerald-900"}`} />
            <div className="min-w-0">
              <p className={`text-xs font-bold leading-tight ${active ? "text-white" : "text-slate-950"}`}>
                {opt.label}
              </p>
              <p className={`text-[11px] leading-tight ${active ? "text-emerald-100" : "text-slate-800"}`}>
                {opt.hint}
              </p>
            </div>
          </button>
        );
      })}
    </div>
  );
}

export function WithinCityPlannerCard({ defaultCity = "Pune" }: { defaultCity?: string }) {
  const navigate = useNavigate();
  const today = new Date();
  const defaultStart = new Date(today.getTime() + 7 * 86400000).toISOString().slice(0, 10);

  const destQuery = useQuery({ queryKey: ["all-destinations"], queryFn: listAllDestinations, staleTime: 10 * 60 * 1000 });
  const destinations = destQuery.data?.items ?? [];

  const [city, setCity] = useState(defaultCity);
  const [startDate, setStartDate] = useState(defaultStart);
  const [days, setDays] = useState(3);
  const [travellers, setTravellers] = useState(2);
  const [budget, setBudget] = useState(15000);
  const [interests, setInterests] = useState<string[]>(["Heritage", "Food"]);
  const [mustSee, setMustSee] = useState("");
  const { reportScreenState, lastUIControlEvent } = useChitragupt();

  useEffect(() => {
    reportScreenState({
      page: "plan",
      planning_mode: "within_city",
      origin: null,
      destination: city,
      visible_dates: { departure_date: startDate },
      travellers,
      visible_budgets: { total_budget: budget },
    });
  }, [budget, city, reportScreenState, startDate, travellers]);

  useEffect(() => {
    if (!lastUIControlEvent) return;
    const { action } = lastUIControlEvent;
    const p = action.payload ?? {};
    if (action.type === "patch_screen_form") {
      const fk = String(p.field ?? "");
      if ((fk === "within_city" || fk === "destination") && p.value) setCity(String(p.value));
      else if (fk === "within_city_days" && p.value != null) setDays(Math.max(1, Math.min(14, Number(p.value) || 1)));
      else if ((fk === "within_city_travellers" || fk === "travellers") && p.value != null) setTravellers(Math.max(1, Math.min(20, Number(p.value) || 1)));
      else if (fk === "within_city_budget" && p.value != null) setBudget(Math.max(1000, Number(p.value) || 1000));
      else if ((fk === "within_city_start_date" || fk === "departure_date") && p.value) setStartDate(String(p.value));
      else if (fk === "within_city_must_see") setMustSee(String(p.value ?? ""));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lastUIControlEvent?.id]);

  const createMut = useMutation({
    mutationFn: () =>
      createWithinCityTrip({
        destination: city,
        departure_date: startDate,
        return_date: addDaysIso(startDate, Math.max(0, days - 1)),
        travellers,
        budget,
        interests,
        pinned_places: mustSee
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
      }),
    onSuccess: (res) => {
      navigate(`/trips/${res.trip_id}/itinerary`);
    },
  });

  const toggleInterest = (item: string) =>
    setInterests((prev) => (prev.includes(item) ? prev.filter((x) => x !== item) : [...prev, item]));

  return (
    <div className="tg-glass-card mx-auto max-w-3xl space-y-5 rounded-2xl border border-white/60 p-6 text-slate-950">
      <div>
        <h2 className="font-display text-xl font-bold text-slate-950">Explore One City</h2>
        <p className="text-xs text-slate-900">
          Pick one place from 50 Indian destinations — we&apos;ll organize your days with smart routes, meal breaks, and local stops.
        </p>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <label className="space-y-1 text-xs font-bold">
          <span>Destination ({destinations.length || 50} places)</span>
          <select
            aria-label="Choose city to explore"
            value={city}
            onChange={(e) => setCity(e.target.value)}
            className="w-full rounded-lg border border-white/60 bg-white/45 px-3 py-2 text-xs font-semibold text-slate-950"
          >
            {destinations.length > 0 ? (
              destinations.map((d) => (
                <option key={d.id} value={d.name}>
                  {d.name} — {d.state}
                </option>
              ))
            ) : (
              <option value={city}>{city}</option>
            )}
          </select>
        </label>

        <label className="space-y-1 text-xs font-bold">
          <span className="inline-flex items-center gap-1"><Calendar className="h-3.5 w-3.5" /> Start Date</span>
          <input
            type="date"
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
            className="w-full rounded-lg border border-white/60 bg-white/45 px-3 py-2 text-xs font-semibold text-slate-950"
          />
        </label>

        <label className="space-y-1 text-xs font-bold">
          <span>Number of Days</span>
          <input
            type="number"
            min={1}
            max={14}
            value={days}
            onChange={(e) => setDays(Math.max(1, Number(e.target.value) || 1))}
            className="w-full rounded-lg border border-white/60 bg-white/45 px-3 py-2 text-xs font-semibold text-slate-950"
          />
        </label>

        <label className="space-y-1 text-xs font-bold">
          <span className="inline-flex items-center gap-1"><Users className="h-3.5 w-3.5" /> Travellers</span>
          <input
            type="number"
            min={1}
            max={20}
            value={travellers}
            onChange={(e) => setTravellers(Math.max(1, Number(e.target.value) || 1))}
            className="w-full rounded-lg border border-white/60 bg-white/45 px-3 py-2 text-xs font-semibold text-slate-950"
          />
        </label>

        <label className="space-y-1 text-xs font-bold sm:col-span-2">
          <span className="inline-flex items-center gap-1"><Wallet className="h-3.5 w-3.5" /> Total Budget (INR)</span>
          <input
            type="number"
            min={1000}
            step={500}
            value={budget}
            onChange={(e) => setBudget(Math.max(1000, Number(e.target.value) || 1000))}
            className="w-full rounded-lg border border-white/60 bg-white/45 px-3 py-2 text-xs font-semibold text-slate-950"
          />
        </label>
      </div>

      <div className="space-y-1.5">
        <p className="text-xs font-bold">What do you enjoy?</p>
        <div className="flex flex-wrap gap-1.5">
          {QUICK_INTERESTS.map((item) => (
            <button
              key={item}
              type="button"
              onClick={() => toggleInterest(item)}
              className={`rounded-full px-3 py-1 text-xs font-semibold transition-all ${
                interests.includes(item)
                  ? "bg-emerald-900 text-white"
                  : "border border-white/60 bg-white/30 text-slate-950 hover:bg-white/50"
              }`}
            >
              {item}
            </button>
          ))}
        </div>
      </div>

      <label className="block space-y-1 text-xs font-bold">
        <span>Must-Visit Places to Keep (optional, comma-separated)</span>
        <input
          type="text"
          value={mustSee}
          onChange={(e) => setMustSee(e.target.value)}
          placeholder="e.g. Shaniwar Wada, Sinhagad Fort"
          className="w-full rounded-lg border border-white/60 bg-white/45 px-3 py-2 text-xs font-medium text-slate-950"
        />
      </label>

      {createMut.isError && (
        <p className="rounded-xl border border-rose-500/40 bg-rose-500/15 px-3 py-2 text-xs font-semibold text-rose-950">
          {createMut.error.message}
        </p>
      )}

      <div className="flex justify-end">
        <Button variant="primary" size="md" onClick={() => createMut.mutate()} disabled={createMut.isPending}>
          {createMut.isPending ? "Creating Plan..." : `Create ${days}-Day ${city} Plan`}
          <ArrowRight className="h-4 w-4" />
        </Button>
      </div>
    </div>
  );
}

export function MultiDestinationPlannerCard({
  initialStops,
}: {
  initialStops?: MultiStopInput[];
}) {
  const navigate = useNavigate();
  const today = new Date();
  const defaultStart = new Date(today.getTime() + 10 * 86400000).toISOString().slice(0, 10);

  const destQuery = useQuery({ queryKey: ["all-destinations"], queryFn: listAllDestinations, staleTime: 10 * 60 * 1000 });
  const destinations = destQuery.data?.items ?? [];
  const maxStops = destQuery.data?.max_multi_destinations ?? 10;

  const [stops, setStops] = useState<MultiStopInput[]>(
    initialStops && initialStops.length >= 2
      ? initialStops
      : [
          { destination: "Pune", stay_days: 2, transport_mode_in: null },
          { destination: "Goa", stay_days: 3, transport_mode_in: "FLIGHT" },
          { destination: "Kochi", stay_days: 2, transport_mode_in: "RAIL" },
        ]
  );
  const [startDate, setStartDate] = useState(defaultStart);
  const [travellers, setTravellers] = useState(2);
  const [totalBudget, setTotalBudget] = useState(45000);
  const [dragIdx, setDragIdx] = useState<number | null>(null);
  const { reportScreenState, lastUIControlEvent } = useChitragupt();

  useEffect(() => {
    reportScreenState({
      page: "plan",
      planning_mode: "multi_destination",
      origin: stops[0]?.destination ?? null,
      destination: stops[stops.length - 1]?.destination ?? null,
      multi_city_stops: stops.map((s) => ({ destination: s.destination, stay_days: s.stay_days })),
      visible_dates: { departure_date: startDate },
      travellers,
      visible_budgets: { total_budget: totalBudget },
    });
  }, [reportScreenState, startDate, stops, totalBudget, travellers]);

  useEffect(() => {
    if (!lastUIControlEvent) return;
    const { action } = lastUIControlEvent;
    const p = action.payload ?? {};
    if (action.type === "set_multi_city_stops" && Array.isArray(p.stops)) {
      const next = (p.stops as Array<{ destination: string; stay_days?: number; transport_mode_in?: string | null }>)
        .filter((s) => s.destination)
        .slice(0, maxStops)
        .map((s, idx) => ({
          destination: s.destination,
          stay_days: Math.max(1, Number(s.stay_days) || 2),
          transport_mode_in: idx === 0 ? null : (s.transport_mode_in ?? "RAIL"),
        }));
      if (next.length >= 2) setStops(next);
    } else if (action.type === "patch_screen_form") {
      const fk = String(p.field ?? "");
      if (fk === "travellers" && p.value != null) setTravellers(Math.max(1, Math.min(20, Number(p.value) || 1)));
      else if (fk === "departure_date" && p.value) setStartDate(String(p.value));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lastUIControlEvent?.id]);

  const createMut = useMutation({
    mutationFn: () =>
      createMultiDestinationTrip({
        destinations: stops,
        start_date: startDate,
        travellers,
        total_budget: totalBudget,
        interests: ["Heritage", "Nature", "Food"],
      }),
    onSuccess: (res) => {
      navigate(`/trips/${res.trip_id}/itinerary`);
    },
  });

  const moveStop = (from: number, to: number) => {
    if (to < 0 || to >= stops.length || from === to) return;
    setStops((prev) => {
      const copy = [...prev];
      const [item] = copy.splice(from, 1);
      copy.splice(to, 0, item!);
      return copy;
    });
  };

  const addStop = () => {
    if (stops.length >= maxStops) return;
    const used = new Set(stops.map((s) => s.destination));
    const next = destinations.find((d) => !used.has(d.name))?.name ?? "Munnar";
    setStops((prev) => [...prev, { destination: next, stay_days: 2, transport_mode_in: "RAIL" }]);
  };

  const totalDays = stops.reduce((acc, s) => acc + Math.max(1, s.stay_days), 0);

  return (
    <div className="tg-glass-card mx-auto max-w-4xl space-y-5 rounded-2xl border border-white/60 p-6 text-slate-950">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="font-display text-xl font-bold text-slate-950">Multi-City Trip</h2>
          <p className="text-xs text-slate-900">
            Every stop connects straight to the next. Drag to reorder — we&apos;ll update travel legs, days, and budget together.
          </p>
        </div>
        <span className="rounded-full bg-emerald-900/15 px-3 py-1 text-xs font-bold text-emerald-950">
          {totalDays} days total • {stops.length}/{maxStops} stops
        </span>
      </div>

      {/* Ordered Route Summary Strip */}
      <div className="flex flex-wrap items-center gap-1.5 rounded-xl border border-white/55 bg-white/25 px-3 py-2 text-xs font-bold text-slate-950">
        {stops.map((s, idx) => (
          <span key={`${s.destination}-${idx}`} className="inline-flex items-center gap-1.5">
            {idx > 0 && <ArrowRight className="h-3.5 w-3.5 text-emerald-900" />}
            <span className="rounded-full bg-emerald-900/15 px-2.5 py-0.5">{s.destination} ({s.stay_days}d)</span>
          </span>
        ))}
      </div>

      {/* Drag-and-drop Ordered Destination Cards */}
      <div className="space-y-2.5">
        {stops.map((stop, idx) => (
          <div
            key={`${idx}-${stop.destination}`}
            draggable
            onDragStart={() => setDragIdx(idx)}
            onDragOver={(e) => e.preventDefault()}
            onDrop={() => {
              if (dragIdx !== null) moveStop(dragIdx, idx);
              setDragIdx(null);
            }}
            className="flex flex-wrap items-center gap-2.5 rounded-xl border border-white/60 bg-white/30 p-3 shadow-sm"
          >
            <GripVertical className="h-4 w-4 cursor-grab text-slate-700" />
            <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-emerald-900 text-xs font-bold text-white">
              {idx + 1}
            </span>

            <select
              aria-label={`Destination ${idx + 1}`}
              value={stop.destination}
              onChange={(e) =>
                setStops((prev) => prev.map((x, i) => (i === idx ? { ...x, destination: e.target.value } : x)))
              }
              className="min-w-[160px] flex-1 rounded-lg border border-white/60 bg-white/55 px-2.5 py-1.5 text-xs font-bold text-slate-950"
            >
              {destinations.length > 0 ? (
                destinations.map((d) => (
                  <option key={d.id} value={d.name}>
                    {d.name} ({d.state})
                  </option>
                ))
              ) : (
                <option value={stop.destination}>{stop.destination}</option>
              )}
            </select>

            <label className="inline-flex items-center gap-1 text-xs font-bold">
              <span>Days:</span>
              <input
                type="number"
                min={1}
                max={10}
                value={stop.stay_days}
                onChange={(e) =>
                  setStops((prev) =>
                    prev.map((x, i) => (i === idx ? { ...x, stay_days: Math.max(1, Number(e.target.value) || 1) } : x))
                  )
                }
                className="w-14 rounded-lg border border-white/60 bg-white/55 px-2 py-1 text-xs font-bold text-slate-950"
              />
            </label>

            {idx > 0 && (
              <select
                aria-label={`Travel mode to ${stop.destination}`}
                value={stop.transport_mode_in ?? ""}
                onChange={(e) =>
                  setStops((prev) =>
                    prev.map((x, i) =>
                      i === idx ? { ...x, transport_mode_in: e.target.value || null } : x
                    )
                  )
                }
                className="rounded-lg border border-white/60 bg-white/55 px-2 py-1 text-xs font-semibold text-slate-950"
              >
                <option value="">Best option</option>
                <option value="FLIGHT">Flight</option>
                <option value="RAIL">Train</option>
                <option value="BUS">Bus</option>
                <option value="DRIVE">Car / Cab</option>
              </select>
            )}

            <div className="flex items-center gap-1">
              <button
                type="button"
                aria-label={`Move ${stop.destination} up`}
                onClick={() => moveStop(idx, idx - 1)}
                disabled={idx === 0}
                className="rounded-md border border-white/60 bg-white/40 p-1 hover:bg-white/70 disabled:opacity-40"
              >
                <ArrowUp className="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                aria-label={`Move ${stop.destination} down`}
                onClick={() => moveStop(idx, idx + 1)}
                disabled={idx === stops.length - 1}
                className="rounded-md border border-white/60 bg-white/40 p-1 hover:bg-white/70 disabled:opacity-40"
              >
                <ArrowDown className="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                aria-label={`Remove ${stop.destination}`}
                onClick={() => stops.length > 2 && setStops((prev) => prev.filter((_, i) => i !== idx))}
                disabled={stops.length <= 2}
                className="rounded-md border border-white/60 bg-white/40 p-1 text-rose-900 hover:bg-rose-100 disabled:opacity-40"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        ))}
      </div>

      <Button variant="secondary" size="sm" onClick={addStop} disabled={stops.length >= maxStops}>
        <Plus className="h-3.5 w-3.5" />
        Add Next Stop
      </Button>

      <div className="grid gap-3 border-t border-white/45 pt-4 sm:grid-cols-3">
        <label className="space-y-1 text-xs font-bold">
          <span>Start Date</span>
          <input
            type="date"
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
            className="w-full rounded-lg border border-white/60 bg-white/45 px-3 py-2 text-xs font-semibold text-slate-950"
          />
        </label>
        <label className="space-y-1 text-xs font-bold">
          <span>Travellers</span>
          <input
            type="number"
            min={1}
            max={20}
            value={travellers}
            onChange={(e) => setTravellers(Math.max(1, Number(e.target.value) || 1))}
            className="w-full rounded-lg border border-white/60 bg-white/45 px-3 py-2 text-xs font-semibold text-slate-950"
          />
        </label>
        <label className="space-y-1 text-xs font-bold">
          <span>Total Budget (INR)</span>
          <input
            type="number"
            min={2000}
            step={1000}
            value={totalBudget}
            onChange={(e) => setTotalBudget(Math.max(2000, Number(e.target.value) || 2000))}
            className="w-full rounded-lg border border-white/60 bg-white/45 px-3 py-2 text-xs font-semibold text-slate-950"
          />
        </label>
      </div>

      {createMut.isError && (
        <p className="rounded-xl border border-rose-500/40 bg-rose-500/15 px-3 py-2 text-xs font-semibold text-rose-950">
          {createMut.error.message}
        </p>
      )}

      <div className="flex justify-end">
        <Button variant="primary" size="md" onClick={() => createMut.mutate()} disabled={createMut.isPending}>
          {createMut.isPending ? "Building Your Journey..." : "Create Multi-City Trip"}
          <ArrowRight className="h-4 w-4" />
        </Button>
      </div>
    </div>
  );
}
