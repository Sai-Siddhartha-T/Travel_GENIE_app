import { CheckCircle2, Circle, XCircle } from "lucide-react";
import { Card } from "../../../components/ui/Card";

const STAGES = [
  { key: "validated", label: "Intent & Validation" },
  { key: "created", label: "Trip Persisted" },
  { key: "research_completed", label: "Attraction Discovery" },
  { key: "routes_retrieved", label: "Route Matrix" },
  { key: "planned", label: "OR-Tools Optimization" },
  { key: "awaiting_review", label: "HITL Review" },
  { key: "completed", label: "Approved & Finalized" },
];

export function WorkflowStepper({ workflowStatus }: { workflowStatus: string }) {
  const isFailed = workflowStatus === "failed" || workflowStatus === "rejected" || workflowStatus === "no_attractions";
  const currentIdx = STAGES.findIndex((s) => s.key === workflowStatus);

  return (
    <Card className="space-y-3">
      <div className="flex items-center justify-between">
        <h3 className="font-display text-sm font-semibold text-ink">
          LangGraph Workflow Pipeline
        </h3>
        <span className="rounded-full bg-surface-muted px-2.5 py-0.5 text-[11px] font-medium text-ink">
          {workflowStatus}
        </span>
      </div>

      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4 lg:grid-cols-7">
        {STAGES.map((stage, idx) => {
          const done = !isFailed && (currentIdx >= idx || workflowStatus === "completed");
          return (
            <div
              key={stage.key}
              className={`flex items-center gap-1.5 rounded-lg border px-2.5 py-2 text-[11px] font-medium ${
                done
                  ? "border-success/30 bg-success/5 text-success"
                  : isFailed && idx === Math.max(0, currentIdx)
                  ? "border-danger/30 bg-danger/5 text-danger"
                  : "border-border bg-surface-muted/40 text-ink-muted"
              }`}
            >
              {done ? (
                <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
              ) : isFailed && idx === Math.max(0, currentIdx) ? (
                <XCircle className="h-3.5 w-3.5 shrink-0" />
              ) : (
                <Circle className="h-3.5 w-3.5 shrink-0" />
              )}
              <span className="truncate">{stage.label}</span>
            </div>
          );
        })}
      </div>
    </Card>
  );
}
