type ProvenanceKind = "verified" | "estimated" | "mock" | "unknown";

const STYLES: Record<ProvenanceKind, string> = {
  verified: "bg-success/10 text-success border-success/20",
  estimated: "bg-warning/10 text-warning border-warning/20",
  mock: "bg-amber-500/10 text-amber-800 border-amber-500/20",
  unknown: "bg-surface-muted text-ink-muted border-border",
};

const LABELS: Record<ProvenanceKind, string> = {
  verified: "Verified",
  estimated: "Estimated",
  mock: "Mock Fixture",
  unknown: "Unverified / Unknown",
};

export function ProvenanceBadge({
  kind,
  label,
}: {
  kind: ProvenanceKind;
  label?: string;
}) {
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2 py-0.5 text-[11px] font-medium ${STYLES[kind]}`}
    >
      {label ?? LABELS[kind]}
    </span>
  );
}
