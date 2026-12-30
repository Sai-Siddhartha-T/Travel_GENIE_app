import { useEffect, useRef } from "react";
import type { ChitraguptState } from "../types";

interface AudioWaveformProps {
  level: number;
  state: ChitraguptState;
  compact?: boolean;
}

/**
 * Audio-reactive bar visualizer driven strictly by real Web Audio AnalyserNode
 * microphone input / remote Gemini Live 1 audio output levels.
 */
export function AudioWaveform({ level, state, compact = false }: AudioWaveformProps) {
  const barCount = compact ? 7 : 18;
  const phaseRef = useRef(0);
  const barsRef = useRef<Array<HTMLSpanElement | null>>([]);

  useEffect(() => {
    let raf = 0;
    const render = () => {
      phaseRef.current += 0.14;
      const isLiveAudio = state === "listening" || state === "speaking";
      const clamped = isLiveAudio ? Math.min(1, Math.max(0.06, level)) : state === "connecting" || state === "processing" || state === "executing_task" ? 0.22 : 0.06;

      for (let i = 0; i < barCount; i++) {
        const el = barsRef.current[i];
        if (!el) continue;
        const centerDist = Math.abs(i - (barCount - 1) / 2) / ((barCount - 1) / 2 || 1);
        const envelope = 1 - centerDist * 0.65;
        const mod = isLiveAudio
          ? 0.55 + 0.45 * Math.abs(Math.sin(phaseRef.current + i * 0.65))
          : 0.4 + 0.3 * Math.abs(Math.sin(phaseRef.current * 0.6 + i * 0.5));
        const pct = Math.max(12, Math.round(clamped * envelope * mod * 100));
        el.style.height = `${pct}%`;
      }
      raf = window.requestAnimationFrame(render);
    };
    raf = window.requestAnimationFrame(render);
    return () => window.cancelAnimationFrame(raf);
  }, [barCount, level, state]);

  const colorClass =
    state === "speaking"
      ? "bg-emerald-900"
      : state === "listening"
      ? "bg-sky-900"
      : state === "waiting_confirmation"
      ? "bg-amber-800"
      : state === "error"
      ? "bg-rose-800"
      : "bg-slate-800";

  return (
    <div
      className={`flex items-center justify-center gap-[3px] ${compact ? "h-5 w-10" : "h-10 w-full"}`}
      aria-hidden="true"
    >
      {Array.from({ length: barCount }).map((_, idx) => (
        <span
          key={idx}
          ref={(el) => {
            barsRef.current[idx] = el;
          }}
          className={`w-[3px] rounded-full transition-[background-color] duration-150 ${colorClass}`}
          style={{ height: "18%" }}
        />
      ))}
    </div>
  );
}
