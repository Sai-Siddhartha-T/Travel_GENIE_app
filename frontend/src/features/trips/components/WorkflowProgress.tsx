import { useQuery } from "@tanstack/react-query";
import { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { getTripWorkflow } from "../../../api/trips";
import { Card } from "../../../components/ui/Card";
import { ErrorState, LoadingState } from "../../../components/ui/StatusStates";

const STATUS_LABELS: Record<string, string> = {
  registered: "Creating trip...",
  validated: "Validating requirements...",
  created: "Trip created, starting research...",
  research_completed: "Attractions discovered, retrieving routes...",
  routes_retrieved: "Routes retrieved, optimizing itinerary...",
  planned: "Itinerary optimized, validating schedule...",
  awaiting_review: "Ready for your review!",
  completed: "Completed",
  failed: "Workflow failed",
  no_attractions: "No attractions found",
};

const TERMINAL_STATES = new Set([
  "awaiting_review",
  "completed",
  "rejected",
  "failed",
  "no_attractions",
]);

export function WorkflowProgress({ tripId }: { tripId: string }) {
  const navigate = useNavigate();

  const { data, error } = useQuery({
    queryKey: ["trip-workflow", tripId],
    queryFn: () => getTripWorkflow(tripId),
    refetchInterval: (query) => {
      const status = query.state.data?.workflow_status;
      return status && TERMINAL_STATES.has(status) ? false : 1500;
    },
  });

  useEffect(() => {
    if (data?.workflow_status === "awaiting_review" || data?.workflow_status === "completed") {
      navigate(`/trips/${tripId}`);
    }
  }, [data?.workflow_status, navigate, tripId]);

  if (error) {
    return (
      <Card className="mx-auto max-w-xl">
        <ErrorState title="Workflow monitoring error" message={error.message} />
      </Card>
    );
  }

  const status = data?.workflow_status ?? "registered";
  const label = STATUS_LABELS[status] ?? `Status: ${status}`;

  return (
    <Card className="mx-auto max-w-xl space-y-4">
      <h2 className="font-display text-xl font-semibold text-ink">
        Building Your Itinerary
      </h2>
      {status === "failed" || status === "no_attractions" ? (
        <ErrorState title="Could not complete itinerary" message={label} />
      ) : (
        <LoadingState message={label} />
      )}
    </Card>
  );
}
