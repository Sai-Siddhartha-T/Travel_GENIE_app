import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, CheckCircle2, Pencil, ShieldAlert } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ApiError } from "../api/client";
import { getTrip, getTripItinerary, submitDecision } from "../api/trips";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { EmptyState, ErrorState, LoadingState } from "../components/ui/StatusStates";
import { useChitragupt } from "../features/chitragupt/ChitraguptProvider";
import { CityVfxStage } from "../features/destinations/components/CityVfxStage";
import { CITIES } from "../features/destinations/data/cities";
import { loadCityHeroImage } from "../features/destinations/data/cityScenes";
import { SupplierHotelSearch } from "../features/approvals/components/SupplierHotelSearch";
import { BookingExecutionSection } from "../features/approvals/components/BookingExecutionSection";
import { ProvenanceBadge } from "../features/itinerary/components/ProvenanceBadge";

export function ApprovalsPage() {
  const { tripId = "" } = useParams<{ tripId: string }>();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [feedback, setFeedback] = useState("");
  const [confirmApprove, setConfirmApprove] = useState(false);
  const [executionLaunched, setExecutionLaunched] = useState(false);
  const [originHero, setOriginHero] = useState<string | null>(null);
  const [destHero, setDestHero] = useState<string | null>(null);
  const { reportScreenState, lastUIControlEvent } = useChitragupt();

  // Never report PII or payment fields on Approvals page — only non-sensitive metadata
  useEffect(() => {
    reportScreenState({
      page: "approvals",
      active_trip_id: tripId || null,
      filled_field_names: feedback.trim() ? ["feedback_note"] : [],
    });
  }, [feedback, reportScreenState, tripId]);

  useEffect(() => {
    if (!lastUIControlEvent) return;
    const { action } = lastUIControlEvent;
    const p = action.payload ?? {};
    // Only allow safe non-financial feedback_note patch — never bypass HITL approve/pay buttons!
    if (action.type === "patch_screen_form" && p.field === "feedback_note") {
      setFeedback(String(p.value ?? ""));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lastUIControlEvent?.id]);

  const tripQuery = useQuery({
    queryKey: ["trip", tripId],
    queryFn: () => getTrip(tripId),
    enabled: Boolean(tripId),
  });

  const itineraryQuery = useQuery({
    queryKey: ["trip-itinerary", tripId],
    queryFn: () => getTripItinerary(tripId),
    enabled: Boolean(tripId),
  });

  const decisionMutation = useMutation({
    mutationFn: (decision: "approve" | "reject") => {
      const workflowId = tripQuery.data?.workflow?.workflow_id ?? "";
      const version = itineraryQuery.data?.current_version ?? 0;
      const hash = itineraryQuery.data?.content_hash ?? "";
      return submitDecision(workflowId, tripId, {
        itinerary_version: version,
        content_hash: hash,
        decision,
        feedback: feedback.trim(),
      });
    },
    onSuccess: async (_data, decision) => {
      setConfirmApprove(false);
      if (decision === "approve") {
        setExecutionLaunched(true);
      }
      await queryClient.invalidateQueries({ queryKey: ["trip", tripId] });
      await queryClient.invalidateQueries({ queryKey: ["trip-itinerary", tripId] });
    },
    onError: async (err) => {
      if (err instanceof ApiError && err.status === 409) {
        await queryClient.invalidateQueries({ queryKey: ["trip", tripId] });
        await queryClient.invalidateQueries({ queryKey: ["trip-itinerary", tripId] });
      }
    },
  });

  const trip = tripQuery.data;
  const itinerary = itineraryQuery.data;
  const proposal = itinerary?.proposal;

  const originCity = useMemo(
    () =>
      CITIES.find((c) => c.name.toLowerCase() === (trip?.origin ?? "Pune").toLowerCase()) ??
      CITIES[0]!,
    [trip?.origin]
  );
  const destCity = useMemo(
    () =>
      CITIES.find((c) => c.name.toLowerCase() === (trip?.destination ?? "Hyderabad").toLowerCase()) ??
      CITIES[1]!,
    [trip?.destination]
  );

  useEffect(() => {
    let active = true;
    loadCityHeroImage(originCity.id).then((u) => active && setOriginHero(u));
    return () => {
      active = false;
    };
  }, [originCity.id]);

  useEffect(() => {
    let active = true;
    loadCityHeroImage(destCity.id).then((u) => active && setDestHero(u));
    return () => {
      active = false;
    };
  }, [destCity.id]);

  if (tripQuery.isLoading || itineraryQuery.isLoading) {
    return (
      <div className="tg-glass-scope min-h-[calc(100vh-4rem)] bg-stone-950 p-8 text-white">
        <LoadingState message="Loading Approval Centre..." />
      </div>
    );
  }

  if (tripQuery.error) {
    return (
      <div className="tg-glass-scope min-h-[calc(100vh-4rem)] bg-stone-950 p-8 text-white">
        <ErrorState title="Unable to load trip" message={tripQuery.error.message} />
      </div>
    );
  }

  if (!trip || !itinerary || !proposal) {
    return (
      <EmptyState
        title="No itinerary version available for review"
        description="Return to the Command Centre once itinerary optimization completes."
      />
    );
  }

  const isAwaitingReview = trip.workflow.workflow_status === "awaiting_review";
  const hasHash = Boolean(itinerary.content_hash && itinerary.current_version > 0);

  return (
    <div className="tg-glass-scope tg-theme-page relative isolate min-h-[calc(100vh-4rem)] w-full overflow-x-hidden bg-stone-950 text-ink">
      {/* Split-screen VFX city backdrop matching Command Centre & Plan */}
      <div className="pointer-events-none fixed inset-0 top-14 z-0 grid w-full grid-cols-1 opacity-90 md:grid-cols-2">
        <div className="relative h-full w-full">
          <CityVfxStage city={originCity} role="Origin" fallbackHero={originHero} paired={false} />
        </div>
        <div className="relative hidden h-full w-full border-l border-white/10 md:block">
          <CityVfxStage city={destCity} role="Destination" fallbackHero={destHero} paired={false} />
        </div>
      </div>

      <div className="relative z-10 mx-auto max-w-7xl space-y-6 px-4 py-7 sm:px-6 lg:px-8">
      <Card className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Link
            to={`/trips/${tripId}`}
            className="inline-flex items-center gap-1.5 text-xs font-medium text-accent hover:underline"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Command Centre
          </Link>
          <h1 className="mt-1 font-display text-2xl font-semibold text-ink">
            Approve & Finalize — {trip.origin} → {trip.destination}
          </h1>
        </div>
        <div className="flex items-center gap-2">
          <ProvenanceBadge
            kind={proposal.is_mock_data ? "mock" : "verified"}
            label={`Version ${itinerary.current_version}`}
          />
          <ProvenanceBadge
            kind={trip.workflow.approval_status === "approved" ? "verified" : "estimated"}
            label={`Approval: ${trip.workflow.approval_status}`}
          />
        </div>
      </Card>

      {decisionMutation.error && (
        <ErrorState
          title={
            decisionMutation.error instanceof ApiError && decisionMutation.error.status === 409
              ? "Stale itinerary version (409 Conflict) — state refreshed"
              : "Decision submission failed"
          }
          message={decisionMutation.error.message}
        />
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        <div className="space-y-6 lg:col-span-7">
          <Card className="space-y-3">
            <h2 className="font-display text-lg font-semibold text-ink">
              Itinerary Summary ({proposal.visits.length} stops)
            </h2>
            <ul className="divide-y divide-border text-sm">
              {proposal.visits.map((v) => (
                <li key={`${v.day}-${v.place_id}`} className="flex items-center justify-between py-2.5">
                  <div>
                    <p className="font-medium text-ink">
                      Day {v.day}: {v.name}
                    </p>
                    <p className="text-xs text-ink-muted">
                      {v.category} • Hours: {v.opening_hours_status} • Source: {v.source}
                    </p>
                  </div>
                  <span className="text-xs text-ink-muted">
                    {v.visit_minutes != null ? `${v.visit_minutes} min` : "Duration unknown"}
                  </span>
                </li>
              ))}
            </ul>
            <p className="font-mono text-[11px] text-ink-muted">
              Content Hash: {itinerary.content_hash ?? "unavailable"}
            </p>
          </Card>

        </div>

        <div className="space-y-4 lg:col-span-5">
          <Card className="space-y-4">
            <h2 className="font-display text-lg font-semibold text-ink">
              Human Decision
            </h2>
            <p className="text-xs text-ink-muted">
              Approving this itinerary saves your confirmation and opens travel &amp; hotel booking.
            </p>

            <div className="flex flex-col gap-1.5">
              <label htmlFor="hitl-feedback" className="text-xs font-medium text-ink">
                Reviewer Notes (optional)
              </label>
              <textarea
                id="hitl-feedback"
                rows={3}
                value={feedback}
                onChange={(e) => setFeedback(e.target.value)}
                disabled={!isAwaitingReview || decisionMutation.isPending}
                placeholder="Add optional notes before approving..."
                className="w-full rounded-lg border border-border bg-surface p-2.5 text-sm text-ink focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
              />
            </div>

            {!isAwaitingReview ? (
              <div className="space-y-3">
                <p className="rounded-lg bg-surface-muted p-3 text-xs text-ink-muted">
                  Workflow is currently <strong>{trip.workflow.workflow_status}</strong>; approval recorded.
                </p>
                {!executionLaunched && (
                  <Button
                    variant="primary"
                    className="w-full"
                    onClick={() => setExecutionLaunched(true)}
                  >
                    <CheckCircle2 className="h-4 w-4" />
                    Launch Travel & Hotel Booking
                  </Button>
                )}
                <Button
                  variant="secondary"
                  className="w-full"
                  onClick={() =>
                    navigate(
                      trip.origin
                        ? `/plan?origin=${encodeURIComponent(trip.origin)}&destination=${encodeURIComponent(trip.destination)}`
                        : `/plan?mode=within_city&destination=${encodeURIComponent(trip.destination)}`
                    )
                  }
                >
                  <Pencil className="h-4 w-4" />
                  Edit Itinerary
                </Button>
              </div>
            ) : (
              <div className="space-y-3">
                {!confirmApprove ? (
                  <Button
                    variant="primary"
                    className="w-full"
                    disabled={!hasHash || decisionMutation.isPending}
                    onClick={() => setConfirmApprove(true)}
                  >
                    <CheckCircle2 className="h-4 w-4" />
                    Approve Itinerary
                  </Button>
                ) : (
                  <div className="space-y-2 rounded-lg border border-accent/30 bg-accent/5 p-3">
                    <p className="text-xs font-medium text-ink">
                      Confirm approval of Version {itinerary.current_version}?
                    </p>
                    <div className="flex gap-2">
                      <Button
                        variant="primary"
                        size="sm"
                        className="flex-1"
                        disabled={decisionMutation.isPending}
                        onClick={() => decisionMutation.mutate("approve")}
                      >
                        {decisionMutation.isPending ? "Submitting..." : "Confirm Approve"}
                      </Button>
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => setConfirmApprove(false)}
                      >
                        Cancel
                      </Button>
                    </div>
                  </div>
                )}

                <Button
                  variant="secondary"
                  className="w-full"
                  onClick={() =>
                    navigate(
                      trip.origin
                        ? `/plan?origin=${encodeURIComponent(trip.origin)}&destination=${encodeURIComponent(trip.destination)}`
                        : `/plan?mode=within_city&destination=${encodeURIComponent(trip.destination)}`
                    )
                  }
                >
                  <Pencil className="h-4 w-4" />
                  Edit Itinerary
                </Button>
              </div>
            )}

            <div className="rounded-lg border border-border bg-surface-muted/60 p-3 text-xs text-ink-muted">
              <div className="flex items-center gap-1.5 font-semibold text-ink">
                <ShieldAlert className="h-4 w-4 text-warning" />
                Finalization Summary
              </div>
              <p className="mt-1">
                Approving this itinerary saves your finalized travel plan for {trip.origin} → {trip.destination}.
              </p>
            </div>
          </Card>
        </div>
      </div>

      <SupplierHotelSearch travellers={trip.travellers} key={trip.trip_id} tripId={trip.trip_id} limit={Number(trip.budget)} currency={trip.currency} />
      <BookingExecutionSection
        trip={trip}
        executionLaunched={executionLaunched}
        onBackToReview={() => setExecutionLaunched(false)}
      />
      </div>
    </div>
  );
}
