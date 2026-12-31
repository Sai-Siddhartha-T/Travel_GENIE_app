import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  FastForward,
  History,
  Pin,
  RefreshCw,
  RotateCcw,
  Sparkles,
} from "lucide-react";
import { useEffect, useState } from "react";
import {
  approveTripReplan,
  diffItineraryVersions,
  getTripProgress,
  previewTripReplan,
  rejectTripReplan,
  restoreItineraryVersion,
  updateActivityProgress,
  type ReplanPreviewResponse,
} from "../../../api/platform";
import { Button } from "../../../components/ui/Button";
import { Card } from "../../../components/ui/Card";
import { useChitragupt } from "../../chitragupt/ChitraguptProvider";

export function ActiveTripReplanPanel({
  tripId,
  selectedDay,
}: {
  tripId: string;
  selectedDay: number;
}) {
  const queryClient = useQueryClient();
  const [showReplanForm, setShowReplanForm] = useState(false);
  const [showHistory, setShowHistory] = useState(false);
  const [scope, setScope] = useState<
    "remaining_days" | "selected_day" | "extend_trip" | "shorten_trip" | "remaining_destinations"
  >("remaining_days");
  const [instruction, setInstruction] = useState("");
  const [remainingBudget, setRemainingBudget] = useState("");
  const [skipDest, setSkipDest] = useState("");
  const [preview, setPreview] = useState<ReplanPreviewResponse | null>(null);
  const [diffText, setDiffText] = useState<string | null>(null);
  const { reportScreenState, lastUIControlEvent } = useChitragupt();

  useEffect(() => {
    reportScreenState({
      replan_form_open: showReplanForm,
      history_open: showHistory,
    });
  }, [reportScreenState, showHistory, showReplanForm]);

  useEffect(() => {
    if (!lastUIControlEvent) return;
    const { action } = lastUIControlEvent;
    const p = action.payload ?? {};
    if (action.type === "trigger_ui_control") {
      const ctrl = String(p.control ?? "");
      if (ctrl === "toggle_replan_form") setShowReplanForm((v) => !v);
      else if (ctrl === "open_replan_form") setShowReplanForm(true);
      else if (ctrl === "close_replan_form") setShowReplanForm(false);
      else if (ctrl === "toggle_version_history") setShowHistory((v) => !v);
    } else if (action.type === "patch_screen_form") {
      const fk = String(p.field ?? "");
      if (fk === "replan_instruction") {
        setInstruction(String(p.value ?? ""));
        setShowReplanForm(true);
      } else if (fk === "replan_budget") {
        setRemainingBudget(String(p.value ?? ""));
        setShowReplanForm(true);
      } else if (fk === "replan_skip_dest") {
        setSkipDest(String(p.value ?? ""));
        setShowReplanForm(true);
      } else if (fk === "replan_scope") {
        const sc = String(p.value ?? "");
        if (["remaining_days", "selected_day", "extend_trip", "shorten_trip", "remaining_destinations"].includes(sc)) {
          setScope(sc as typeof scope);
          setShowReplanForm(true);
        }
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lastUIControlEvent?.id]);

  const progressQuery = useQuery({
    queryKey: ["trip-progress", tripId],
    queryFn: () => getTripProgress(tripId),
    enabled: Boolean(tripId),
  });

  const refreshAll = () => {
    void queryClient.invalidateQueries({ queryKey: ["trip-progress", tripId] });
    void queryClient.invalidateQueries({ queryKey: ["trip-itinerary", tripId] });
    void queryClient.invalidateQueries({ queryKey: ["trip", tripId] });
  };

  const actMut = useMutation({
    mutationFn: (vars: {
      placeId: string;
      day: number;
      name: string;
      status: "COMPLETED" | "SKIPPED" | "IN_PROGRESS" | "NOT_STARTED";
      isPinned?: boolean;
    }) =>
      updateActivityProgress(tripId, vars.placeId, {
        status: vars.status,
        day: vars.day,
        place_name: vars.name,
        is_pinned: vars.isPinned,
      }),
    onSuccess: () => refreshAll(),
  });

  const previewMut = useMutation({
    mutationFn: () =>
      previewTripReplan(tripId, {
        scope,
        target_day: scope === "selected_day" ? selectedDay : undefined,
        instruction: instruction.trim() || `Update ${scope.replace(/_/g, " ")}`,
        remaining_budget_inr: remainingBudget ? Number(remainingBudget) : undefined,
        extend_or_shorten_days: scope === "extend_trip" ? 1 : scope === "shorten_trip" ? -1 : undefined,
        skip_destination: skipDest || undefined,
      }),
    onSuccess: (res) => setPreview(res),
  });

  const approveMut = useMutation({
    mutationFn: (reqId: string) => approveTripReplan(tripId, reqId),
    onSuccess: () => {
      setPreview(null);
      setShowReplanForm(false);
      setInstruction("");
      refreshAll();
    },
  });

  const rejectMut = useMutation({
    mutationFn: (reqId: string) => rejectTripReplan(tripId, reqId),
    onSuccess: () => setPreview(null),
  });

  const restoreMut = useMutation({
    mutationFn: (ver: number) => restoreItineraryVersion(tripId, ver),
    onSuccess: () => refreshAll(),
  });

  const snap = progressQuery.data;
  if (!snap) return null;

  const activeDayData = snap.days.find((d) => d.day === selectedDay) ?? snap.days[0];
  const modeLabel =
    snap.trip_mode === "within_city"
      ? "Explore One City"
      : snap.trip_mode === "multi_destination"
      ? "Multi-City Trip"
      : "City to City";

  return (
    <Card className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="font-display text-base font-bold text-ink">My Trip Progress</h2>
            <span className="rounded-full bg-emerald-900/15 px-2.5 py-0.5 text-[11px] font-bold text-emerald-950">
              {modeLabel}
            </span>
            <span className="rounded-full bg-white/40 px-2.5 py-0.5 text-[11px] font-bold text-ink">
              Plan {snap.current_version}
            </span>
          </div>
          <p className="text-xs text-ink-muted">
            Day {snap.current_day} of {snap.total_days} • {snap.counts.completed} done • {snap.counts.skipped} skipped •{" "}
            {snap.counts.upcoming} upcoming
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" size="sm" onClick={() => setShowHistory((v) => !v)}>
            <History className="h-3.5 w-3.5" />
            Earlier Plans ({snap.versions.length})
          </Button>
          <Button variant="primary" size="sm" onClick={() => setShowReplanForm((v) => !v)}>
            <RefreshCw className="h-3.5 w-3.5" />
            Update Remaining Days
          </Button>
        </div>
      </div>

      {/* Multi-City Ordered Route Strip */}
      {snap.destinations.length > 1 && (
        <div className="flex flex-wrap items-center gap-1.5 rounded-xl border border-white/55 bg-white/20 px-3 py-2 text-xs font-bold text-ink">
          {snap.destinations.map((d, idx) => (
            <span key={d.destination_id + idx} className="inline-flex items-center gap-1.5">
              {idx > 0 && <ArrowRight className="h-3.5 w-3.5 text-emerald-900" />}
              <span className="rounded-full bg-emerald-900/15 px-2.5 py-0.5">
                {d.destination_name} ({d.stay_days}d)
              </span>
            </span>
          ))}
        </div>
      )}

      {/* Selected Day Manual Progress Controls */}
      {activeDayData && activeDayData.activities.length > 0 && (
        <div className="space-y-2">
          <p className="text-xs font-bold text-ink">Day {activeDayData.day} Stops ({activeDayData.date})</p>
          <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {activeDayData.activities.map((a) => (
              <div
                key={a.place_id}
                className="flex flex-col justify-between gap-2 rounded-xl border border-white/60 bg-white/25 p-3 text-xs"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="font-bold text-ink">{a.name}</p>
                    <p className="text-[11px] text-ink-muted">
                      {a.start_time ?? ""} • {a.status === "COMPLETED" ? "Done" : a.status === "SKIPPED" ? "Skipped" : a.status === "IN_PROGRESS" ? "Happening now" : "Upcoming"}
                    </p>
                  </div>
                  <button
                    type="button"
                    title={a.is_pinned ? "Pinned — kept during updates" : "Pin so updates keep this stop"}
                    onClick={() =>
                      actMut.mutate({
                        placeId: a.place_id,
                        day: a.day,
                        name: a.name,
                        status: (a.status === "COMPLETED" || a.status === "SKIPPED" || a.status === "IN_PROGRESS" ? a.status : "NOT_STARTED"),
                        isPinned: !a.is_pinned,
                      })
                    }
                    className={`rounded-md p-1 ${a.is_pinned ? "bg-emerald-900 text-white" : "bg-white/40 text-ink hover:bg-white/70"}`}
                  >
                    <Pin className="h-3 w-3" />
                  </button>
                </div>
                <div className="flex gap-1.5">
                  <button
                    type="button"
                    onClick={() => actMut.mutate({ placeId: a.place_id, day: a.day, name: a.name, status: "COMPLETED", isPinned: a.is_pinned })}
                    className={`inline-flex flex-1 items-center justify-center gap-1 rounded-lg px-2 py-1 text-[11px] font-bold ${
                      a.status === "COMPLETED" ? "bg-emerald-800 text-white" : "bg-white/45 text-ink hover:bg-white/70"
                    }`}
                  >
                    <CheckCircle2 className="h-3 w-3" /> Done
                  </button>
                  <button
                    type="button"
                    onClick={() => actMut.mutate({ placeId: a.place_id, day: a.day, name: a.name, status: "SKIPPED", isPinned: a.is_pinned })}
                    className={`inline-flex flex-1 items-center justify-center gap-1 rounded-lg px-2 py-1 text-[11px] font-bold ${
                      a.status === "SKIPPED" ? "bg-amber-700 text-white" : "bg-white/45 text-ink hover:bg-white/70"
                    }`}
                  >
                    <FastForward className="h-3 w-3" /> Skip
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Update Remaining Days Form */}
      {showReplanForm && !preview && (
        <div className="space-y-3 rounded-xl border border-emerald-900/25 bg-white/25 p-4">
          <div className="grid gap-3 sm:grid-cols-3">
            <label className="space-y-1 text-xs font-bold">
              <span>What should we update?</span>
              <select
                value={scope}
                onChange={(e) => setScope(e.target.value as typeof scope)}
                className="w-full rounded-lg border border-white/60 bg-white/55 px-2.5 py-2 text-xs font-semibold text-ink"
              >
                <option value="remaining_days">All remaining days</option>
                <option value="selected_day">Just Day {selectedDay}</option>
                <option value="extend_trip">Add 1 extra day</option>
                <option value="shorten_trip">Remove 1 day</option>
                {snap.destinations.length > 1 && (
                  <option value="remaining_destinations">Skip a remaining city</option>
                )}
              </select>
            </label>

            <label className="space-y-1 text-xs font-bold">
              <span>New Budget Limit (optional)</span>
              <input
                type="number"
                value={remainingBudget}
                onChange={(e) => setRemainingBudget(e.target.value)}
                placeholder="e.g. 5000"
                className="w-full rounded-lg border border-white/60 bg-white/55 px-2.5 py-2 text-xs font-semibold text-ink"
              />
            </label>

            {scope === "remaining_destinations" && (
              <label className="space-y-1 text-xs font-bold">
                <span>City to skip</span>
                <select
                  value={skipDest}
                  onChange={(e) => setSkipDest(e.target.value)}
                  className="w-full rounded-lg border border-white/60 bg-white/55 px-2.5 py-2 text-xs font-semibold text-ink"
                >
                  <option value="">Choose city...</option>
                  {snap.destinations.map((d) => (
                    <option key={d.destination_id} value={d.destination_name}>
                      {d.destination_name}
                    </option>
                  ))}
                </select>
              </label>
            )}
          </div>

          <label className="block space-y-1 text-xs font-bold">
            <span>Tell us what you&apos;d like instead</span>
            <input
              type="text"
              value={instruction}
              onChange={(e) => setInstruction(e.target.value)}
              placeholder="e.g. More beaches and food spots, less museums"
              className="w-full rounded-lg border border-white/60 bg-white/55 px-3 py-2 text-xs font-medium text-ink"
            />
          </label>

          <div className="flex justify-end gap-2">
            <Button variant="secondary" size="sm" onClick={() => setShowReplanForm(false)}>
              Cancel
            </Button>
            <Button variant="primary" size="sm" onClick={() => previewMut.mutate()} disabled={previewMut.isPending}>
              <Sparkles className="h-3.5 w-3.5" />
              {previewMut.isPending ? "Preparing Preview..." : "Preview Changes"}
            </Button>
          </div>
        </div>
      )}

      {/* Before vs Proposed Plan Review (Approval Required!) */}
      {preview && (
        <div className="space-y-3 rounded-xl border border-amber-500/45 bg-amber-500/10 p-4 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="font-bold text-ink">
              Review Proposed Changes (Plan {preview.base_version} → New Plan)
            </p>
            <span className="font-bold text-emerald-950">
              Budget: ₹{preview.diff_summary.budget_before_inr.toLocaleString("en-IN")} → ₹
              {preview.diff_summary.budget_after_inr.toLocaleString("en-IN")}
            </span>
          </div>

          {preview.booking_conflicts.length > 0 && (
            <div className="space-y-1 rounded-lg border border-rose-500/40 bg-rose-500/15 p-2.5 text-rose-950">
              <p className="flex items-center gap-1 font-bold">
                <AlertTriangle className="h-3.5 w-3.5" /> Booking Warning
              </p>
              {preview.booking_conflicts.map((c, i) => (
                <p key={i}>{c.warning}</p>
              ))}
            </div>
          )}

          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <p className="font-bold text-emerald-950">Added ({preview.diff_summary.added_count})</p>
              <ul className="mt-1 list-disc pl-4 text-[11px] text-ink">
                {preview.diff_summary.added.slice(0, 6).map((a, i) => (
                  <li key={i}>Day {a.day}: {a.name}</li>
                ))}
                {preview.diff_summary.added_count === 0 && <li>None</li>}
              </ul>
            </div>
            <div>
              <p className="font-bold text-rose-950">Removed ({preview.diff_summary.removed_count})</p>
              <ul className="mt-1 list-disc pl-4 text-[11px] text-ink">
                {preview.diff_summary.removed.slice(0, 6).map((r, i) => (
                  <li key={i}>Day {r.day}: {r.name}</li>
                ))}
                {preview.diff_summary.removed_count === 0 && <li>None</li>}
              </ul>
            </div>
          </div>

          <div className="flex justify-end gap-2">
            <Button variant="secondary" size="sm" onClick={() => rejectMut.mutate(preview.replanning_request_id)}>
              Keep Current Plan
            </Button>
            <Button variant="primary" size="sm" onClick={() => approveMut.mutate(preview.replanning_request_id)}>
              Apply Changes
            </Button>
          </div>
        </div>
      )}

      {/* Earlier Saved Plans Timeline */}
      {showHistory && (
        <div className="space-y-2 rounded-xl border border-white/55 bg-white/20 p-3 text-xs">
          <p className="font-bold text-ink">Earlier Saved Plans</p>
          <div className="flex flex-wrap gap-2">
            {snap.versions.map((v) => (
              <div
                key={v.version}
                className="inline-flex items-center gap-2 rounded-lg border border-white/60 bg-white/40 px-2.5 py-1.5"
              >
                <span className="font-bold text-ink">
                  Plan {v.version} {v.version === snap.current_version ? "(Current)" : ""}
                </span>
                {v.version !== snap.current_version && (
                  <>
                    <button
                      type="button"
                      onClick={async () => {
                        const d = await diffItineraryVersions(tripId, v.version, snap.current_version);
                        setDiffText(`Plan ${d.from_version} vs ${d.to_version}: +${d.added.length} added, -${d.removed.length} removed, budget change ₹${d.budget_delta_inr}`);
                      }}
                      className="text-[11px] font-bold text-emerald-950 underline"
                    >
                      Compare
                    </button>
                    <button
                      type="button"
                      onClick={() => restoreMut.mutate(v.version)}
                      className="inline-flex items-center gap-0.5 text-[11px] font-bold text-slate-900 underline"
                    >
                      <RotateCcw className="h-3 w-3" /> Restore
                    </button>
                  </>
                )}
              </div>
            ))}
          </div>
          {diffText && <p className="text-[11px] font-semibold text-emerald-950">{diffText}</p>}
        </div>
      )}
    </Card>
  );
}
