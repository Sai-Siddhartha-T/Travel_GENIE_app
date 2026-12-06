import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, CheckCircle2, ShieldAlert, XCircle } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ApiError } from "../api/client";
import { getTrip, getTripItinerary, submitDecision } from "../api/trips";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { EmptyState, ErrorState, LoadingState } from "../components/ui/StatusStates";
import { BudgetPanel } from "../features/itinerary/components/BudgetPanel";
import { ProvenanceBadge } from "../features/itinerary/components/ProvenanceBadge";

export function ApprovalsPage() {
  const { tripId = "" } = useParams<{ tripId: string }>();
  const queryClient = useQueryClient();
  const [feedback, setFeedback] = useState("");
  const [confirmApprove, setConfirmApprove] = useState(false);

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
      const version = itineraryQuery.data?.current_version ?? 0;
      const hash = itineraryQuery.data?.content_hash ?? "";
      return submitDecision(tripId, {
        itinerary_version: version,
        content_hash: hash,
        decision,
        feedback: feedback.trim(),
      });
    },
    onSuccess: async () => {
      setConfirmApprove(false);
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

  if (tripQuery.isLoading || itineraryQuery.isLoading) {
    return <LoadingState message="Loading HITL Approval Centre..." />;
  }

  if (tripQuery.error) {
    return <ErrorState title="Unable to load trip" message={tripQuery.error.message} />;
  }

  const trip = tripQuery.data;
  const itinerary = itineraryQuery.data;
  const proposal = itinerary?.proposal;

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
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Link
            to={`/trips/${tripId}`}
            className="inline-flex items-center gap-1.5 text-xs font-medium text-accent hover:underline"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Command Centre
          </Link>
          <h1 className="mt-1 font-display text-2xl font-semibold text-ink">
            Execution & Approval Centre — {trip.origin} → {trip.destination}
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
      </div>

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

          <BudgetPanel
            totalBudget={trip.budget}
            currency={trip.currency}
            proposal={proposal}
          />
        </div>

        <div className="space-y-4 lg:col-span-5">
          <Card className="space-y-4">
            <h2 className="font-display text-lg font-semibold text-ink">
              Human Decision
            </h2>
            <p className="text-xs text-ink-muted">
              Approving this itinerary records your HITL decision in PostgreSQL. It does not execute any external bookings or payments.
            </p>

            <div className="flex flex-col gap-1.5">
              <label htmlFor="hitl-feedback" className="text-xs font-medium text-ink">
                Reviewer Feedback (required for rejection)
              </label>
              <textarea
                id="hitl-feedback"
                rows={3}
                value={feedback}
                onChange={(e) => setFeedback(e.target.value)}
                disabled={!isAwaitingReview || decisionMutation.isPending}
                placeholder="Add notes or reason for rejection..."
                className="w-full rounded-lg border border-border bg-surface p-2.5 text-sm text-ink focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
              />
            </div>

            {!isAwaitingReview ? (
              <p className="rounded-lg bg-surface-muted p-3 text-xs text-ink-muted">
                Workflow is currently <strong>{trip.workflow.workflow_status}</strong>; no pending HITL decision is required.
              </p>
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
                  variant="danger"
                  className="w-full"
                  disabled={!hasHash || !feedback.trim() || decisionMutation.isPending}
                  onClick={() => decisionMutation.mutate("reject")}
                >
                  <XCircle className="h-4 w-4" />
                  Reject Itinerary
                </Button>
              </div>
            )}

            <div className="rounded-lg border border-border bg-surface-muted/60 p-3 text-xs text-ink-muted">
              <div className="flex items-center gap-1.5 font-semibold text-ink">
                <ShieldAlert className="h-4 w-4 text-warning" />
                Booking Execution Gate
              </div>
              <p className="mt-1">
                Flight, hotel, and local ride booking providers are not integrated yet. Approving this itinerary finalizes your plan in PostgreSQL without executing external bookings or payments.
              </p>
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}
