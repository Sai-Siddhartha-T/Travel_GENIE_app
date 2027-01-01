import {
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Mic,
  MicOff,
  PhoneOff,
  RefreshCw,
  Send,
  ShieldAlert,
  Sparkles,
  Square,
  XCircle,
} from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { Button } from "../../../components/ui/Button";
import { useChitragupt } from "../ChitraguptProvider";
import type { ChitraguptState } from "../types";
import { AudioWaveform } from "./AudioWaveform";

function renderInlineMarkdown(text: string): ReactNode[] {
  const nodes: ReactNode[] = [];
  const pattern = /(\*\*[^*]+\*\*|`[^`]+`|\*[^*\n]+\*)/g;
  let lastIndex = 0;
  let match: RegExpExecArray | null;
  let key = 0;
  while ((match = pattern.exec(text)) !== null) {
    if (match.index > lastIndex) {
      nodes.push(text.slice(lastIndex, match.index));
    }
    const token = match[0];
    if (token.startsWith("**") && token.endsWith("**")) {
      nodes.push(
        <strong key={key++} className="font-bold text-slate-950">
          {token.slice(2, -2)}
        </strong>
      );
    } else if (token.startsWith("`") && token.endsWith("`")) {
      nodes.push(
        <code
          key={key++}
          className="rounded border border-slate-950/15 bg-white/35 px-1 py-0.5 font-mono text-[10.5px] font-semibold text-slate-950"
        >
          {token.slice(1, -1)}
        </code>
      );
    } else if (token.startsWith("*") && token.endsWith("*")) {
      nodes.push(
        <em key={key++} className="italic">
          {token.slice(1, -1)}
        </em>
      );
    }
    lastIndex = pattern.lastIndex;
  }
  if (lastIndex < text.length) {
    nodes.push(text.slice(lastIndex));
  }
  return nodes;
}

const STATE_LABEL: Record<ChitraguptState, string> = {
  disconnected: "Ready",
  connecting: "Connecting...",
  listening: "Listening",
  processing: "Thinking...",
  speaking: "Speaking",
  executing_task: "Executing...",
  waiting_confirmation: "Approval Needed",
  interrupted: "Interrupted",
  reconnecting: "Reconnecting...",
  error: "Error",
};

const STATE_DOT: Record<ChitraguptState, string> = {
  disconnected: "bg-slate-600",
  connecting: "bg-amber-600 animate-pulse",
  listening: "bg-sky-700 animate-pulse",
  processing: "bg-emerald-800 animate-pulse",
  speaking: "bg-emerald-700 animate-pulse",
  executing_task: "bg-amber-700 animate-pulse",
  waiting_confirmation: "bg-amber-700",
  interrupted: "bg-slate-700",
  reconnecting: "bg-amber-700 animate-pulse",
  error: "bg-rose-700",
};

export function ChitraguptDock() {
  const {
    state,
    isExpanded,
    setIsExpanded,
    audioLevel,
    isMuted,
    toggleMute,
    errorMessage,
    transcripts,
    liveAssistantBuffer,
    toolActivity,
    pendingConfirmation,
    lastEmotion,
    thinkingInfo,
    recalledMemoriesCount,
    lastEngine,
    activeTripId,
    startVoiceSession,
    stopVoiceSession,
    interruptAssistant,
    sendText,
    resolveConfirmation,
  } = useChitragupt();

  const [draft, setDraft] = useState("");
  const transcriptEndRef = useRef<HTMLDivElement | null>(null);
  const isConnected =
    state !== "disconnected" && state !== "error";

  useEffect(() => {
    if (isExpanded) {
      transcriptEndRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
    }
  }, [isExpanded, transcripts.length, liveAssistantBuffer]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!draft.trim()) return;
    const text = draft;
    setDraft("");
    void sendText(text);
  };

  return (
    <div
      className="fixed bottom-3 end-3 z-40 flex max-w-[calc(100vw-1.5rem)] flex-col items-end gap-2.5 sm:bottom-4 sm:end-4 sm:max-w-[calc(100vw-2rem)]"
      aria-label="GENIE Chitragupt Voice Assistant"
    >
      {/* Expandable Ultra-Transparent Crystal Glass Panel */}
      {isExpanded && (
        <div className="tg-glass-card flex max-h-[80vh] w-[380px] max-w-[calc(100vw-2rem)] flex-col overflow-hidden rounded-2xl border border-white/60 text-slate-950 ring-1 ring-slate-950/15 shadow-[inset_0_1px_0_rgba(255,255,255,0.78),0_16px_48px_rgba(15,23,42,0.22)]">
          {/* Header */}
          <div className="flex shrink-0 items-center justify-between border-b border-white/50 px-4 py-2.5">
            <div className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-emerald-900" />
              <div>
                <p className="font-display text-sm font-bold leading-tight text-slate-950">
                  GENIE — CHITRAGUPT
                </p>
                <p className="flex items-center gap-1.5 text-[11px] font-semibold text-slate-950">
                  <span className={`h-2 w-2 rounded-full ${STATE_DOT[state]}`} />
                  {STATE_LABEL[state]} • {lastEngine === "gemini_agentic" ? "Agentic OS" : "Gemini Live 1"}
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => setIsExpanded(false)}
              aria-label="Collapse Chitragupt panel"
              className="rounded-lg p-1.5 text-slate-950 hover:bg-white/25"
            >
              <ChevronDown className="h-4 w-4" />
            </button>
          </div>

          {/* Live Audio Waveform & Controls */}
          <div className="shrink-0 space-y-2 border-b border-white/40 bg-white/10 px-4 py-2">
            <AudioWaveform level={audioLevel} state={state} />
            <div className="flex flex-wrap items-center justify-center gap-2">
              {!isConnected ? (
                <Button variant="primary" size="sm" onClick={() => void startVoiceSession()}>
                  <Mic className="h-3.5 w-3.5" />
                  Start Voice
                </Button>
              ) : (
                <>
                  <Button variant="secondary" size="sm" onClick={toggleMute}>
                    {isMuted ? <MicOff className="h-3.5 w-3.5" /> : <Mic className="h-3.5 w-3.5" />}
                    {isMuted ? "Unmute" : "Mute"}
                  </Button>
                  <Button variant="secondary" size="sm" onClick={interruptAssistant}>
                    <Square className="h-3 w-3" />
                    Stop
                  </Button>
                  <Button variant="danger" size="sm" onClick={() => void stopVoiceSession()}>
                    <PhoneOff className="h-3.5 w-3.5" />
                    End
                  </Button>
                </>
              )}
            </div>
          </div>

          {/* Error Banner with Reconnect */}
          {errorMessage && (
            <div className="flex items-start justify-between gap-2 border-b border-rose-500/30 bg-rose-500/15 px-4 py-2.5 text-xs text-slate-950">
              <span>{errorMessage}</span>
              <button
                type="button"
                onClick={() => void startVoiceSession()}
                className="inline-flex shrink-0 items-center gap-1 rounded-md bg-white/50 px-2 py-1 text-[11px] font-bold hover:bg-white/70"
              >
                <RefreshCw className="h-3 w-3" />
                Retry
              </button>
            </div>
          )}

          {/* HITL 3-Stage Confirmation Card */}
          {pendingConfirmation && (
            <div className="space-y-2 border-b border-amber-500/40 bg-amber-500/15 px-4 py-3 text-xs">
              <div className="flex items-center gap-1.5 font-bold text-slate-950">
                <ShieldAlert className="h-4 w-4 text-amber-900" />
                Confirmation Required: {pendingConfirmation.toolName.replace(/_/g, " ")}
              </div>
              <p className="text-slate-950">{renderInlineMarkdown(pendingConfirmation.prompt)}</p>
              <div className="flex gap-2">
                <Button
                  variant="primary"
                  size="sm"
                  className="flex-1"
                  onClick={() => void resolveConfirmation("confirm")}
                >
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  Confirm
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  className="flex-1"
                  onClick={() => void resolveConfirmation("cancel")}
                >
                  <XCircle className="h-3.5 w-3.5" />
                  Cancel
                </Button>
              </div>
            </div>
          )}

          {/* Reasoning Mode, Emotion & Semantic Memory Strip */}
          {(thinkingInfo || (lastEmotion && lastEmotion.label !== "neutral") || recalledMemoriesCount > 0) && (
            <div className="flex shrink-0 flex-wrap items-center gap-1.5 border-b border-white/40 bg-white/10 px-4 py-1.5">
              {thinkingInfo && (
                <span
                  title={`Mode: ${thinkingInfo.thinking_level} (${thinkingInfo.task_type.replace(/_/g, " ")})`}
                  className="inline-flex items-center gap-1 rounded-full border border-emerald-900/35 bg-white/30 px-2 py-0.5 text-[10px] font-bold text-slate-950"
                >
                  {thinkingInfo.ui_label}
                </span>
              )}
              {lastEmotion && lastEmotion.label !== "neutral" && (
                <span className="inline-flex items-center gap-1 rounded-full border border-white/55 bg-white/20 px-2 py-0.5 text-[10px] font-bold text-slate-950">
                  tone: {lastEmotion.label}
                  {lastEmotion.urgency === "high" ? " • priority" : ""}
                </span>
              )}
              {recalledMemoriesCount > 0 && (
                <span className="inline-flex items-center gap-1 rounded-full border border-white/55 bg-white/20 px-2 py-0.5 text-[10px] font-bold text-slate-950">
                  {recalledMemoriesCount} memories recalled
                </span>
              )}
            </div>
          )}

          {/* Tool Activity Strip */}
          {toolActivity.length > 0 && (
            <div className="flex max-h-14 shrink-0 flex-wrap gap-1 overflow-y-auto border-b border-white/40 px-4 py-1.5">
              {toolActivity.slice(0, 6).map((act) => (
                <span
                  key={act.id}
                  title={act.summary}
                  className="inline-flex max-w-full items-center gap-1 truncate rounded-full border border-white/55 bg-white/20 px-2 py-0.5 text-[10px] font-bold text-slate-950"
                >
                  {act.toolName.replace(/_/g, " ")} • {act.status}
                </span>
              ))}
            </div>
          )}

          {/* Live Transcripts */}
          <div className="min-h-[96px] flex-1 space-y-2 overflow-y-auto px-4 py-2.5 text-xs">
            {transcripts.length === 0 && !liveAssistantBuffer && (
              <p className="text-center font-medium text-slate-950">
                Speak naturally or type below: &ldquo;Compare flights and hotels to Goa under ₹4,000&rdquo;, &ldquo;Remember I am vegetarian&rdquo;, or &ldquo;Show my past bookings&rdquo;.
              </p>
            )}
            {transcripts.slice(-14).map((item) => (
              <div
                key={item.id}
                className={`rounded-xl px-3 py-2 ${
                  item.role === "user"
                    ? "ml-6 bg-emerald-950/90 text-white"
                    : "mr-4 border border-white/55 bg-white/25 text-slate-950"
                }`}
              >
                <p className="text-[10px] font-bold uppercase opacity-80">
                  {item.role === "user" ? "You" : "Chitragupt"} • {item.source}
                </p>
                <p className="mt-0.5 whitespace-pre-wrap leading-relaxed">
                  {item.role === "assistant" ? renderInlineMarkdown(item.content) : item.content}
                </p>
              </div>
            ))}
            {liveAssistantBuffer && (
              <div className="mr-4 rounded-xl border border-white/55 bg-white/25 px-3 py-2 text-slate-950">
                <p className="text-[10px] font-bold uppercase opacity-80">Chitragupt • live</p>
                <p className="mt-0.5 leading-relaxed">{renderInlineMarkdown(liveAssistantBuffer)}</p>
              </div>
            )}
            <div ref={transcriptEndRef} />
          </div>

          {/* Text Input Fallback + Link to Full History */}
          <form onSubmit={handleSubmit} className="shrink-0 space-y-2 border-t border-white/45 bg-white/10 px-3 py-2.5">
            <div className="flex items-center gap-1.5">
              <input
                id="chitragupt-composer-input"
                name="chitragupt-message"
                type="text"
                value={draft}
                onChange={(e) => setDraft(e.target.value)}
                placeholder="Type a command or ask Chitragupt..."
                aria-label="Message Chitragupt"
                className="min-h-[36px] flex-1 rounded-lg border border-white/60 bg-white/30 px-3 py-2 text-xs font-semibold text-slate-950 placeholder:text-slate-800 focus:border-emerald-900 focus:outline-none"
              />
              <Button
                type="submit"
                variant="primary"
                size="sm"
                aria-label="Send command"
                disabled={!draft.trim() || state === "executing_task"}
              >
                <Send className="h-3.5 w-3.5" />
              </Button>
            </div>
            {activeTripId && (
              <div className="flex justify-end">
                <Link
                  to={`/trips/${activeTripId}/assistant`}
                  className="text-[11px] font-bold text-emerald-950 hover:underline"
                >
                  Open full conversation history →
                </Link>
              </div>
            )}
          </form>
        </div>
      )}

      {/* Persistent Floating Ultra-Glass Pill */}
      <button
        type="button"
        onClick={() => setIsExpanded(!isExpanded)}
        className="tg-glass-card inline-flex items-center gap-2 rounded-full border border-white/60 px-3 py-1.5 text-slate-950 ring-1 ring-slate-950/15 shadow-[inset_0_1px_0_rgba(255,255,255,0.78),0_10px_28px_rgba(15,23,42,0.22)] transition-all hover:brightness-105 sm:gap-2.5 sm:px-4 sm:py-2"
      >
        <span className={`h-2.5 w-2.5 rounded-full ${STATE_DOT[state]}`} />
        <span className="font-display text-xs font-bold tracking-wide text-slate-950">
          CHITRAGUPT
        </span>
        {isConnected ? (
          <AudioWaveform level={audioLevel} state={state} compact />
        ) : (
          <span className="hidden text-[11px] font-semibold text-slate-900 sm:inline">{STATE_LABEL[state]}</span>
        )}
        {isExpanded ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronUp className="h-3.5 w-3.5" />}
      </button>
    </div>
  );
}
