import { AlertTriangle, Inbox, Loader2 } from "lucide-react";

export function LoadingState({ message = "Loading..." }: { message?: string }) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 py-12 text-ink-muted" role="status">
      <Loader2 className="h-6 w-6 animate-spin text-accent" />
      <p className="text-sm">{message}</p>
    </div>
  );
}

export function ErrorState({
  title = "Something went wrong",
  message,
}: {
  title?: string;
  message: string;
}) {
  return (
    <div
      className="flex items-start gap-3 rounded-xl border border-danger/30 bg-danger/5 p-4 text-sm text-danger"
      role="alert"
    >
      <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0" />
      <div>
        <p className="font-semibold">{title}</p>
        <p className="mt-0.5 text-ink-muted">{message}</p>
      </div>
    </div>
  );
}

export function EmptyState({
  title,
  description,
}: {
  title: string;
  description: string;
}) {
  return (
    <div className="tg-glass-card flex flex-col items-center justify-center rounded-2xl border border-white/60 bg-white/30 px-6 py-12 text-center text-slate-950 ring-1 ring-slate-950/15 shadow-[inset_0_1px_0_rgba(255,255,255,0.78),0_10px_32px_rgba(15,23,42,0.18)] backdrop-blur-md">
      <Inbox className="h-8 w-8 text-slate-950" />
      <h3 className="mt-3 text-base font-bold text-slate-950">{title}</h3>
      <p className="mt-1 max-w-md text-sm font-medium text-slate-900">{description}</p>
    </div>
  );
}
