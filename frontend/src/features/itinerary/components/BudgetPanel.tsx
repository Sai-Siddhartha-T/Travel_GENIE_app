import { Minus, Plus, RotateCcw, Star, Utensils, Wallet } from "lucide-react";
import { useMemo, useState } from "react";
import type { IndiaFlightItem } from "../../../api/trips";
import { Card } from "../../../components/ui/Card";
import type { ItineraryProposal } from "../../../types/api";
import type { RankedOptionItem } from "./DecisionIntelligencePanel";
import { ProvenanceBadge } from "./ProvenanceBadge";

interface BudgetPanelProps {
  totalBudget: number | string;
  currency: string;
  travellers?: number;
  totalDays?: number;
  proposal?: ItineraryProposal | null;
  restaurants?: RankedOptionItem[];
  outboundFlights?: IndiaFlightItem[];
}

interface DiningItem {
  name: string;
  category: string;
  explanation: string;
  rating: string | null;
  estPerPerson: number;
  tier: "Budget-Friendly" | "Mid-Range" | "Premium";
}

export function BudgetPanel({
  totalBudget,
  currency,
  travellers = 2,
  totalDays = 3,
  restaurants = [],
  outboundFlights = [],
}: BudgetPanelProps) {
  const initialBudget = Math.max(5000, Number(totalBudget) || 30000);
  const [dynamicBudget, setDynamicBudget] = useState<number>(initialBudget);
  const [tierFilter, setTierFilter] = useState<"all" | "Budget-Friendly" | "Mid-Range" | "Premium">("all");

  let savedHotelTotal = 0;
  let savedHotelName = "Recommended Stay";
  let savedMode = "FLIGHT";
  if (typeof window !== "undefined") {
    try {
      const hRaw = window.localStorage.getItem("tg_selected_hotel");
      if (hRaw) {
        const h = JSON.parse(hRaw) as { name?: string; totalStayInr?: number };
        savedHotelTotal = Number(h.totalStayInr ?? 0);
        if (h.name) savedHotelName = h.name;
      }
      savedMode = (window.localStorage.getItem("tg_intercity_mode") ?? "FLIGHT").toUpperCase();
    } catch {
      // ignore storage errors
    }
  }

  const safeDays = Math.max(1, totalDays);
  const safeTravellers = Math.max(1, travellers);

  // Intercity Travel is a FIXED ticket cost based on your travel mode & live SerpApi fares (not % of budget)
  const lowestLiveFlightInr = useMemo(() => {
    const fares = outboundFlights
      .map((f) => (f.fare_paise != null ? Math.round(f.fare_paise / 100) : null))
      .filter((v): v is number => v != null && v > 0);
    return fares.length > 0 ? Math.min(...fares) : null;
  }, [outboundFlights]);

  const fixedTransportCost = useMemo(() => {
    if (savedMode === "TRAIN") return 950 * safeTravellers;
    if (savedMode === "BUS") return 1100 * safeTravellers;
    if (savedMode === "CAR") return 6500;
    return lowestLiveFlightInr ?? 4200 * safeTravellers;
  }, [savedMode, safeTravellers, lowestLiveFlightInr]);

  const groupBudget = Math.max(5000, dynamicBudget);
  const transportAlloc = fixedTransportCost;
  // Hotel amount is static/fixed from Plan & Launch selection (or initial trip stay budget)
  const hotelAlloc =
    savedHotelTotal > 0 ? savedHotelTotal : Math.round(initialBudget * 0.35);
  const remainingForFoodAndLocal = Math.max(0, groupBudget - transportAlloc - hotelAlloc);
  const foodAlloc = Math.round(remainingForFoodAndLocal * 0.65);
  const localAndActivitiesAlloc = Math.max(0, remainingForFoodAndLocal - foodAlloc);
  const plannedTotal = transportAlloc + hotelAlloc + foodAlloc + localAndActivitiesAlloc;
  const overBudget = transportAlloc + hotelAlloc > groupBudget;

  const dailyFoodCap = Math.round(foodAlloc / safeDays);
  const perPersonMealCap = Math.max(120, Math.round(dailyFoodCap / (safeTravellers * 2)));

  const allocationRows = [
    {
      label: `Intercity Travel (${savedMode}, ${travellers} pax)`,
      amount: transportAlloc,
      color: "bg-sky-400",
      subtitle: lowestLiveFlightInr && savedMode === "FLIGHT" ? "Fixed Live Ticket Fare" : "Fixed Ticket Estimate",
    },
    {
      label: `Hotel (${savedHotelName})`,
      amount: hotelAlloc,
      color: "bg-emerald-400",
      subtitle: savedHotelTotal > 0 ? "Fixed from Plan & Launch" : "Fixed Stay Allocation",
    },
    {
      label: `Food, Cafes & Dining (${safeDays} days)`,
      amount: foodAlloc,
      color: "bg-amber-400",
      subtitle: "Scales with your budget",
    },
    {
      label: "Local Ola Cabs & Attractions",
      amount: localAndActivitiesAlloc,
      color: "bg-violet-400",
      subtitle: "Scales with your budget",
    },
  ];

  // Build tiered dining list (sorted from less costly to premium) and filter by current perPersonMealCap
  const tieredDining = useMemo(() => {
    const liveItems: DiningItem[] = restaurants.map((opt, idx) => {
      const name = String(opt.candidate?.name ?? `Dining Spot #${idx + 1}`);
      const category = String(opt.candidate?.category ?? "Cafe / Restaurant");
      const rating = opt.candidate?.rating ? String(opt.candidate.rating) : null;
      const rawLevel = Number(opt.candidate?.price_level ?? 0);
      const baseCost =
        rawLevel >= 3
          ? 750
          : rawLevel === 2
          ? 420
          : [140, 260, 420, 620, 880, 1250][idx % 6]!;
      const tier: DiningItem["tier"] =
        baseCost <= 280 ? "Budget-Friendly" : baseCost <= 650 ? "Mid-Range" : "Premium";
      return {
        name,
        category,
        explanation: opt.explanation,
        rating,
        estPerPerson: baseCost,
        tier,
      };
    });

    const curatedTiers: DiningItem[] = [
      {
        name: "Local Irani Chai & Bakery Cafe",
        category: "Quick Bites & Cafe",
        explanation: "Affordable breakfast & evening snacks near city centre",
        rating: "4.4",
        estPerPerson: 130,
        tier: "Budget-Friendly",
      },
      {
        name: "Artisan Coffee Roasters & Bistro",
        category: "Specialty Cafe",
        explanation: "Mid-range brunch, pour-over coffee & continental plates",
        rating: "4.6",
        estPerPerson: 480,
        tier: "Mid-Range",
      },
      {
        name: "Heritage Courtyard Fine Dining",
        category: "Premium Restaurant",
        explanation: "Curated multi-course local tasting menu & ambiance",
        rating: "4.8",
        estPerPerson: 950,
        tier: "Premium",
      },
    ];

    const seen = new Set(liveItems.map((i) => i.name.toLowerCase()));
    const combined = [
      ...liveItems,
      ...curatedTiers.filter((c) => !seen.has(c.name.toLowerCase())),
    ];

    return combined
      .filter((item) => item.estPerPerson <= perPersonMealCap)
      .filter((item) => tierFilter === "all" || item.tier === tierFilter)
      .sort((a, b) => a.estPerPerson - b.estPerPerson);
  }, [restaurants, perPersonMealCap, tierFilter]);

  const adjustBudget = (delta: number) => {
    setDynamicBudget((prev) => Math.max(5000, Math.min(300000, prev + delta)));
  };

  return (
    <Card className="space-y-5">
      {/* Header matching Travel Mobility card */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border pb-3">
        <div>
          <h2 className="flex items-center gap-2 font-display text-base font-semibold text-ink">
            <Wallet className="h-4 w-4 text-accent" />
            Budget Spending Plan & Dining Allocation
          </h2>
          <p className="text-xs text-ink-muted">
            Intercity travel & hotel stay remain fixed from your Plan & Launch selection; extra budget flows into cafes, dining & local activities.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <div className="rounded-xl border border-border bg-surface-muted/40 px-3 py-1.5 text-xs">
            <span className="text-ink-muted">Active Budget: </span>
            <span className="font-semibold text-ink">
              ₹{groupBudget.toLocaleString("en-IN")} {currency}
            </span>
          </div>
          <div
            className={`rounded-xl border px-3 py-1.5 text-xs ${
              overBudget
                ? "border-amber-500/40 bg-amber-500/10"
                : "border-emerald-500/30 bg-emerald-500/10"
            }`}
          >
            <span className={overBudget ? "text-amber-300" : "text-emerald-300"}>
              Planned:{" "}
            </span>
            <span className={`font-semibold ${overBudget ? "text-amber-400" : "text-emerald-400"}`}>
              ₹{plannedTotal.toLocaleString("en-IN")} {currency}
            </span>
          </div>
          <ProvenanceBadge kind="verified" label="Dynamic Budget" />
        </div>
      </div>

      {/* Dynamic Budget Slider & Stepper Controls */}
      <div className="flex flex-wrap items-center gap-3 rounded-xl border border-accent/25 bg-accent/5 p-3.5 text-xs">
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => adjustBudget(-5000)}
            aria-label="Decrease budget by ₹5,000"
            className="inline-flex items-center gap-1 rounded-lg border border-border bg-surface px-2.5 py-1.5 font-semibold text-ink hover:border-accent"
          >
            <Minus className="h-3 w-3" />
            ₹5k
          </button>
          <input
            type="number"
            min={5000}
            max={300000}
            step={1000}
            value={groupBudget}
            onChange={(e) => {
              const val = Number(e.target.value);
              if (Number.isFinite(val)) setDynamicBudget(Math.max(5000, Math.min(300000, val)));
            }}
            aria-label="Planned budget amount in INR"
            className="w-28 rounded-lg border border-border bg-surface px-2.5 py-1.5 font-semibold text-ink"
          />
          <button
            type="button"
            onClick={() => adjustBudget(5000)}
            aria-label="Increase budget by ₹5,000"
            className="inline-flex items-center gap-1 rounded-lg border border-border bg-surface px-2.5 py-1.5 font-semibold text-ink hover:border-accent"
          >
            <Plus className="h-3 w-3" />
            ₹5k
          </button>
        </div>

        <div className="min-w-[180px] flex-1">
          <input
            type="range"
            min={5000}
            max={200000}
            step={2500}
            value={Math.min(200000, groupBudget)}
            onChange={(e) => setDynamicBudget(Number(e.target.value))}
            aria-label="Adjust planned budget slider"
            className="w-full accent-emerald-400"
          />
        </div>

        {groupBudget !== initialBudget && (
          <button
            type="button"
            onClick={() => setDynamicBudget(initialBudget)}
            className="inline-flex items-center gap-1 rounded-lg border border-border bg-surface px-2.5 py-1.5 text-[11px] font-medium text-ink-muted hover:text-ink"
          >
            <RotateCcw className="h-3 w-3" />
            Reset (₹{initialBudget.toLocaleString("en-IN")})
          </button>
        )}
      </div>

      {overBudget && (
        <p className="rounded-xl border border-amber-500/30 bg-amber-500/10 px-3.5 py-2 text-xs text-amber-200">
          Note: Fixed {savedMode} tickets + Hotel stay cost ₹{(transportAlloc + hotelAlloc).toLocaleString("en-IN")}. Increase your budget above ₹{(transportAlloc + hotelAlloc).toLocaleString("en-IN")} to unlock dining & local activity funds.
        </p>
      )}

      {/* 4-Column Horizontal Allocation Grid */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {allocationRows.map((row) => {
          const pct =
            plannedTotal > 0 ? Math.min(100, Math.round((row.amount / plannedTotal) * 100)) : 0;
          return (
            <div
              key={row.label}
              className="space-y-1.5 rounded-xl border border-border bg-surface-muted/40 p-3.5 text-xs"
            >
              <div className="flex items-start justify-between gap-2">
                <span className="line-clamp-1 font-medium text-ink-muted">{row.label}</span>
                <span className="shrink-0 font-semibold text-ink">{pct}%</span>
              </div>
              <p className="font-display text-base font-semibold text-ink">
                ₹{row.amount.toLocaleString("en-IN")}
              </p>
              <p className="text-[10px] text-ink-muted">{row.subtitle}</p>
              <div className="h-1.5 w-full overflow-hidden rounded-full bg-white/10">
                <div
                  className={`h-full rounded-full ${row.color}`}
                  style={{ width: `${pct}%` }}
                />
              </div>
            </div>
          );
        })}
      </div>

      {/* Budget-Fit Cafes, Food & Dining Grid (Sorted Less Costly -> Premium) */}
      <div className="space-y-3 border-t border-border pt-4 text-xs">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="flex items-center gap-1.5 font-semibold uppercase tracking-wider text-ink-muted">
            <Utensils className="h-3.5 w-3.5 text-amber-400" />
            Cafes & Dining Within Budget (₹{dailyFoodCap.toLocaleString("en-IN")}/day • up to ₹{perPersonMealCap.toLocaleString("en-IN")}/pax)
          </span>
          <div className="flex flex-wrap gap-1">
            {(["all", "Budget-Friendly", "Mid-Range", "Premium"] as const).map((tier) => (
              <button
                key={tier}
                type="button"
                onClick={() => setTierFilter(tier)}
                className={`rounded-md px-2 py-0.5 text-[11px] font-medium transition-colors ${
                  tierFilter === tier
                    ? "bg-accent text-white"
                    : "bg-surface-muted text-ink-muted hover:text-ink"
                }`}
              >
                {tier === "all" ? "All (Low → High)" : tier}
              </button>
            ))}
          </div>
        </div>

        {tieredDining.length === 0 ? (
          <p className="rounded-xl border border-border bg-surface-muted/40 p-3 text-ink-muted">
            No {tierFilter === "all" ? "" : `${tierFilter} `}dining spots fit inside ₹{perPersonMealCap}/pax right now. Increase the budget slider above to unlock more cafes & restaurants.
          </p>
        ) : (
          <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
            {tieredDining.slice(0, 6).map((item, idx) => {
              const groupMeal = item.estPerPerson * safeTravellers;
              const tierBadgeClass =
                item.tier === "Premium"
                  ? "bg-amber-500/15 text-amber-300"
                  : item.tier === "Mid-Range"
                  ? "bg-sky-500/15 text-sky-300"
                  : "bg-emerald-500/15 text-emerald-300";

              return (
                <div
                  key={`${item.name}-${idx}`}
                  className="flex flex-col justify-between gap-2 rounded-xl border border-border bg-surface-muted/40 p-3"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <p className="truncate font-semibold text-ink">{item.name}</p>
                      <p className="truncate text-[11px] text-ink-muted">
                        {item.category} • {item.explanation}
                      </p>
                    </div>
                    {item.rating && (
                      <span className="inline-flex shrink-0 items-center gap-0.5 text-[11px] font-medium text-amber-400">
                        <Star className="h-3 w-3 fill-amber-400" />
                        {item.rating}
                      </span>
                    )}
                  </div>
                  <div className="flex items-center justify-between border-t border-white/10 pt-2">
                    <span className="font-semibold text-emerald-400">
                      ~₹{item.estPerPerson}/pax (₹{groupMeal.toLocaleString("en-IN")} grp)
                    </span>
                    <span className={`rounded px-1.5 py-0.5 text-[10px] font-medium ${tierBadgeClass}`}>
                      {item.tier}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </Card>
  );
}
