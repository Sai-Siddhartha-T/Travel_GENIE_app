import type { HTMLAttributes } from "react";

export function Card({ className = "", ...props }: HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={`tg-glass-card rounded-2xl border border-white/60 bg-white/20 p-5 text-slate-950 ring-1 ring-slate-950/15 shadow-[inset_0_1px_0_rgba(255,255,255,0.75),inset_0_-1px_0_rgba(15,23,42,0.08),0_10px_32px_rgba(15,23,42,0.18)] backdrop-blur-md ${className}`}
      {...props}
    />
  );
}
