import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Bot,
  Cpu,
  FileText,
  FolderUp,
  History,
  MessageSquarePlus,
  Mic,
  PhoneOff,
  Send,
  Sparkles,
  Square,
  Trash2,
  Upload,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { getConversation, postConversationMessage } from "../../../api/trips";
import { Button } from "../../../components/ui/Button";
import { Card } from "../../../components/ui/Card";
import { ErrorState, LoadingState } from "../../../components/ui/StatusStates";
import { AudioWaveform } from "../../chitragupt/components/AudioWaveform";
import { useChitragupt } from "../../chitragupt/ChitraguptProvider";
import type { ItineraryProposal, TripResponse } from "../../../types/api";

interface AttachedDocument {
  id: string;
  name: string;
  size: number;
  excerpt: string;
}

interface ChatMessageItem {
  id: string;
  role: "user" | "assistant" | string;
  content: string;
  created_at?: string;
}

interface LocalChatThread {
  id: string;
  title: string;
  updatedAt: string;
  messages: ChatMessageItem[];
}

interface SavedTripConvoRecord {
  tripId: string;
  tripLabel: string;
  updatedAt: string;
  messages: ChatMessageItem[];
}

type LlmChoice = "auto" | "gemini" | "groq" | "ollama";

const ALL_TRIP_CONVOS_KEY = "tg_all_trip_convos_v1";

function loadAllTripConvos(): Record<string, SavedTripConvoRecord> {
  if (typeof window === "undefined") return {};
  try {
    const raw = window.localStorage.getItem(ALL_TRIP_CONVOS_KEY);
    return raw ? (JSON.parse(raw) as Record<string, SavedTripConvoRecord>) : {};
  } catch {
    return {};
  }
}

function saveTripConvoRecord(record: SavedTripConvoRecord) {
  if (typeof window === "undefined") return;
  try {
    const existing = loadAllTripConvos();
    existing[record.tripId] = record;
    window.localStorage.setItem(ALL_TRIP_CONVOS_KEY, JSON.stringify(existing));
  } catch {
    // ignore storage quota errors
  }
}

interface AssistantPanelProps {
  trip: TripResponse;
  proposal?: ItineraryProposal | null;
  onSelectDay?: (day: number) => void;
  onSelectPlace?: (placeId: string) => void;
}

export function AssistantPanel({ trip }: AssistantPanelProps) {
  const chitragupt = useChitragupt();
  const [input, setInput] = useState("");
  const [modelChoice, setModelChoice] = useState<LlmChoice>("auto");
  const [activeThreadId, setActiveThreadId] = useState<string>("trip-main");
  const [allTripConvos, setAllTripConvos] = useState<Record<string, SavedTripConvoRecord>>(
    () => loadAllTripConvos()
  );
  const [localThreads, setLocalThreads] = useState<LocalChatThread[]>(() => {
    if (typeof window === "undefined") return [];
    try {
      const raw = window.localStorage.getItem(`tg_chat_threads_${trip.trip_id}`);
      return raw ? (JSON.parse(raw) as LocalChatThread[]) : [];
    } catch {
      return [];
    }
  });
  const [attachedDocs, setAttachedDocs] = useState<AttachedDocument[]>(() => {
    if (typeof window === "undefined") return [];
    try {
      const raw = window.localStorage.getItem(`tg_rag_docs_${trip.trip_id}`);
      return raw ? (JSON.parse(raw) as AttachedDocument[]) : [];
    } catch {
      return [];
    }
  });
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const folderInputRef = useRef<HTMLInputElement | null>(null);
  const chatEndRef = useRef<HTMLDivElement | null>(null);
  const queryClient = useQueryClient();

  useEffect(() => {
    if (typeof window !== "undefined") {
      window.localStorage.setItem(`tg_rag_docs_${trip.trip_id}`, JSON.stringify(attachedDocs));
    }
  }, [attachedDocs, trip.trip_id]);

  useEffect(() => {
    if (typeof window !== "undefined") {
      window.localStorage.setItem(`tg_chat_threads_${trip.trip_id}`, JSON.stringify(localThreads));
    }
  }, [localThreads, trip.trip_id]);

  const historyQuery = useQuery({
    queryKey: ["trip-conversation", trip.trip_id],
    queryFn: () => getConversation(trip.trip_id),
  });

  // Always save current trip conversation into cross-trip history store
  useEffect(() => {
    const msgs = (historyQuery.data?.messages ?? []).map((m) => ({
      id: m.id,
      role: m.role,
      content: m.content.replace(/^\[MODEL:(auto|gemini|groq|ollama)\]\s*/i, ""),
      created_at: m.created_at,
    }));
    const record: SavedTripConvoRecord = {
      tripId: trip.trip_id,
      tripLabel: `${trip.origin} → ${trip.destination}`,
      updatedAt: new Date().toLocaleDateString("en-IN", { day: "numeric", month: "short" }),
      messages: msgs,
    };
    saveTripConvoRecord(record);
    setAllTripConvos(loadAllTripConvos());
  }, [historyQuery.data, trip.trip_id, trip.origin, trip.destination]);

  const sendMutation = useMutation({
    mutationFn: async ({
      question,
      threadId,
    }: {
      question: string;
      threadId: string;
    }) => {
      const docsPrefix =
        attachedDocs.length > 0
          ? `[Attached Context: ${attachedDocs
              .slice(0, 4)
              .map((d) => `${d.name}: ${d.excerpt.slice(0, 180)}`)
              .join(" | ")}]\n`
          : "";
      const payloadText = `[MODEL:${modelChoice}] ${docsPrefix}${question}`;
      const res = await postConversationMessage(trip.trip_id, payloadText);
      const updated = await getConversation(trip.trip_id);
      return { res, updated, question, threadId };
    },
    onSuccess: async ({ res, updated, question, threadId }) => {
      setInput("");
      await queryClient.setQueryData(["trip-conversation", trip.trip_id], updated);
      if (threadId !== "trip-main" && !threadId.startsWith("saved-trip:")) {
        const assistantMsg =
          updated.messages.find((m) => m.id === res.assistant_message_id) ??
          [...updated.messages].reverse().find((m) => m.role === "assistant");
        setLocalThreads((prev) =>
          prev.map((t) => {
            if (t.id !== threadId) return t;
            const nextMsgs: ChatMessageItem[] = [
              ...t.messages,
              { id: `u-${Date.now()}`, role: "user", content: question },
              {
                id: assistantMsg?.id ?? `a-${Date.now()}`,
                role: "assistant",
                content:
                  assistantMsg?.content ??
                  "Response generated. Ask another question anytime!",
              },
            ];
            return {
              ...t,
              title: t.messages.length === 0 ? question.slice(0, 38) : t.title,
              updatedAt: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
              messages: nextMsgs,
            };
          })
        );
      }
    },
  });

  const handleFilesSelected = async (files: FileList | null) => {
    if (!files || files.length === 0) return;
    const loaded: AttachedDocument[] = [];
    for (const f of Array.from(files).slice(0, 12)) {
      let excerpt = `${f.type || "file"} (${Math.round(f.size / 1024)} KB)`;
      if (f.type.startsWith("text/") || /\.(txt|md|json|csv)$/i.test(f.name)) {
        try {
          excerpt = (await f.text()).slice(0, 400).replace(/\s+/g, " ");
        } catch {
          // keep metadata excerpt
        }
      }
      loaded.push({
        id: `${f.name}-${f.size}-${Date.now()}`,
        name: f.webkitRelativePath || f.name,
        size: f.size,
        excerpt,
      });
    }
    setAttachedDocs((prev) => [...prev, ...loaded].slice(0, 20));
  };

  const handleNewChat = () => {
    const id = `chat-${Date.now()}`;
    const newThread: LocalChatThread = {
      id,
      title: `New Chat ${localThreads.length + 1}`,
      updatedAt: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      messages: [],
    };
    setLocalThreads((prev) => [newThread, ...prev]);
    setActiveThreadId(id);
  };

  const handleDeleteThread = (id: string) => {
    setLocalThreads((prev) => prev.filter((t) => t.id !== id));
    if (activeThreadId === id) {
      setActiveThreadId("trip-main");
    }
  };

  const handleSend = (overrideText?: string) => {
    const q = (overrideText ?? input).trim();
    if (!q || sendMutation.isPending) return;
    if (activeThreadId.startsWith("saved-trip:")) {
      setActiveThreadId("trip-main");
    }
    sendMutation.mutate({ question: q, threadId: activeThreadId });
  };

  const mainMessages: ChatMessageItem[] = (historyQuery.data?.messages ?? []).map((m) => ({
    id: m.id,
    role: m.role,
    content: m.content.replace(/^\[MODEL:(auto|gemini|groq|ollama)\]\s*/i, ""),
    created_at: m.created_at,
  }));

  const otherTripConvos = Object.values(allTripConvos).filter(
    (c) => c.tripId !== trip.trip_id && c.messages.length > 0
  );

  const activeLocalThread = localThreads.find((t) => t.id === activeThreadId);
  const activeSavedTripConvo = activeThreadId.startsWith("saved-trip:")
    ? allTripConvos[activeThreadId.replace("saved-trip:", "")]
    : undefined;

  const displayedMessages =
    activeThreadId === "trip-main"
      ? mainMessages
      : activeSavedTripConvo
      ? activeSavedTripConvo.messages
      : activeLocalThread?.messages ?? [];

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [displayedMessages.length]);

  const quickPrompts = [
    `Best local food & street cafes in ${trip.destination}`,
    `Create a packing checklist for ${trip.travellers} travellers`,
    "Suggest a 3-day budget saving tip",
    "What are the must-try local dishes here?",
  ];

  return (
    <Card id="travel-assistant-section" className="overflow-hidden border-accent/30 p-0">
      <div className="grid min-h-[540px] lg:grid-cols-12">
        {/* Left Sidebar: Conversation History (Current & All Trips), New Chat, Model & Files */}
        <aside className="flex flex-col justify-between gap-4 border-b border-border bg-surface-muted/70 p-5 lg:col-span-4 lg:border-b-0 lg:border-r">
          <div className="space-y-4">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Bot className="h-5 w-5 text-accent" />
                <span className="font-display text-base font-semibold text-ink">
                  AI Assistant & History
                </span>
              </div>
              <Button variant="primary" size="sm" onClick={handleNewChat}>
                <MessageSquarePlus className="h-4 w-4" />
                New Chat
              </Button>
            </div>

            {/* Conversation History Sidebar */}
            <div className="space-y-2">
              <p className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-ink-muted">
                <History className="h-3.5 w-3.5" />
                Conversation History
              </p>
              <div className="max-h-56 space-y-1.5 overflow-y-auto pr-1">
                <button
                  type="button"
                  onClick={() => setActiveThreadId("trip-main")}
                  className={`flex w-full items-center justify-between rounded-xl px-3.5 py-2.5 text-left text-sm transition-colors ${
                    activeThreadId === "trip-main"
                      ? "bg-accent text-white font-semibold shadow-sm"
                      : "bg-surface text-ink-muted hover:text-ink"
                  }`}
                >
                  <span className="truncate">
                    {trip.origin} → {trip.destination} (Current)
                  </span>
                  <span className="ml-2 shrink-0 text-xs opacity-80">
                    {mainMessages.length}
                  </span>
                </button>

                {localThreads.map((t) => (
                  <div
                    key={t.id}
                    className={`flex items-center justify-between gap-1 rounded-xl px-3.5 py-2 text-sm transition-colors ${
                      activeThreadId === t.id
                        ? "bg-accent text-white font-semibold"
                        : "bg-surface text-ink-muted hover:text-ink"
                    }`}
                  >
                    <button
                      type="button"
                      onClick={() => setActiveThreadId(t.id)}
                      className="min-w-0 flex-1 text-left"
                    >
                      <p className="truncate">{t.title}</p>
                      <p className="text-xs opacity-75">
                        {t.messages.length} msgs • {t.updatedAt}
                      </p>
                    </button>
                    <button
                      type="button"
                      aria-label="Delete chat thread"
                      onClick={() => handleDeleteThread(t.id)}
                      className="rounded p-1 opacity-75 hover:opacity-100"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ))}

                {otherTripConvos.length > 0 && (
                  <div className="pt-2">
                    <p className="mb-1 text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
                      Previous Trip Conversations
                    </p>
                    {otherTripConvos.map((saved) => {
                      const savedId = `saved-trip:${saved.tripId}`;
                      return (
                        <button
                          key={saved.tripId}
                          type="button"
                          onClick={() => setActiveThreadId(savedId)}
                          className={`mb-1 flex w-full items-center justify-between rounded-xl px-3 py-2 text-left text-xs transition-colors ${
                            activeThreadId === savedId
                              ? "bg-accent text-white font-semibold"
                              : "bg-surface text-ink-muted hover:text-ink"
                          }`}
                        >
                          <span className="truncate">{saved.tripLabel}</span>
                          <span className="ml-2 shrink-0 opacity-80">
                            {saved.messages.length} msgs
                          </span>
                        </button>
                      );
                    })}
                  </div>
                )}
              </div>
            </div>

            {/* AI Model Selector */}
            <div className="space-y-1.5 border-t border-border pt-3">
              <label className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-ink-muted">
                <Cpu className="h-3.5 w-3.5 text-accent" />
                Choose AI Model
              </label>
              <select
                value={modelChoice}
                onChange={(e) => setModelChoice(e.target.value as LlmChoice)}
                aria-label="Select AI Model"
                className="w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none"
              >
                <option value="auto">Auto (Best Available)</option>
                <option value="gemini">Gemini 2.5 Flash</option>
                <option value="groq">Groq Llama 3.3 70B</option>
                <option value="ollama">Ollama Local</option>
              </select>
            </div>
          </div>

          {/* File & Folder Attachments */}
          <div className="space-y-2 border-t border-border pt-3">
            <span className="text-xs font-semibold uppercase tracking-wider text-ink-muted">
              Uploaded Files & Notes ({attachedDocs.length})
            </span>
            <div className="flex flex-wrap gap-2">
              <input
                ref={fileInputRef}
                type="file"
                multiple
                accept="image/*,.txt,.md,.pdf,.json,.csv"
                className="hidden"
                onChange={(e) => void handleFilesSelected(e.target.files)}
              />
              <input
                ref={folderInputRef}
                type="file"
                multiple
                webkitdirectory=""
                className="hidden"
                onChange={(e) => void handleFilesSelected(e.target.files)}
              />
              <Button
                variant="secondary"
                size="sm"
                onClick={() => fileInputRef.current?.click()}
              >
                <Upload className="h-3.5 w-3.5" />
                Upload File
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => folderInputRef.current?.click()}
              >
                <FolderUp className="h-3.5 w-3.5" />
                Upload Folder
              </Button>
            </div>
            {attachedDocs.length > 0 && (
              <div className="flex max-h-24 flex-wrap gap-1.5 overflow-y-auto pt-1">
                {attachedDocs.map((doc) => (
                  <span
                    key={doc.id}
                    className="inline-flex items-center gap-1 rounded-full border border-border bg-surface px-2.5 py-1 text-xs text-ink"
                  >
                    <FileText className="h-3.5 w-3.5 text-accent" />
                    <span className="max-w-[140px] truncate">{doc.name}</span>
                    <button
                      type="button"
                      aria-label={`Remove ${doc.name}`}
                      onClick={() => setAttachedDocs((prev) => prev.filter((d) => d.id !== doc.id))}
                      className="text-ink-muted hover:text-rose-500"
                    >
                      <Trash2 className="h-3 w-3" />
                    </button>
                  </span>
                ))}
              </div>
            )}
          </div>
        </aside>

        {/* Right Main Chat Area */}
        <div className="flex flex-col justify-between p-5 lg:col-span-8">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2 border-b border-border pb-3">
            <div>
              <h2 className="flex items-center gap-2 font-display text-lg font-semibold text-ink">
                <Sparkles className="h-5 w-5 text-accent" />
                {activeThreadId === "trip-main"
                  ? `Travel-Genie Assistant (${trip.origin} → ${trip.destination})`
                  : activeSavedTripConvo
                  ? `Saved History: ${activeSavedTripConvo.tripLabel}`
                  : activeLocalThread?.title ?? "AI Chat"}
              </h2>
              <p className="text-sm text-ink-muted">
                Ask anything — trip planning, local food, packing lists, or general questions. All conversations are saved automatically.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {chitragupt.state === "disconnected" || chitragupt.state === "error" ? (
                <Button
                  variant="primary"
                  size="sm"
                  onClick={() => void chitragupt.startVoiceSession()}
                >
                  <Mic className="h-3.5 w-3.5" />
                  Speak to Chitragupt
                </Button>
              ) : (
                <div className="flex items-center gap-2 rounded-full border border-white/50 bg-white/30 px-2.5 py-1">
                  <AudioWaveform level={chitragupt.audioLevel} state={chitragupt.state} compact />
                  <button
                    type="button"
                    onClick={chitragupt.interruptAssistant}
                    aria-label="Interrupt Chitragupt"
                    className="rounded p-1 hover:bg-white/40"
                  >
                    <Square className="h-3 w-3 text-slate-950" />
                  </button>
                  <button
                    type="button"
                    onClick={() => void chitragupt.stopVoiceSession()}
                    aria-label="End voice session"
                    className="rounded p-1 text-rose-800 hover:bg-white/40"
                  >
                    <PhoneOff className="h-3.5 w-3.5" />
                  </button>
                </div>
              )}
              <span className="rounded-full bg-accent/15 px-3 py-1 text-xs font-semibold text-accent">
                {modelChoice.toUpperCase()}
              </span>
            </div>
          </div>

          {historyQuery.isLoading && activeThreadId === "trip-main" ? (
            <LoadingState message="Loading conversation history..." />
          ) : historyQuery.error && activeThreadId === "trip-main" ? (
            <ErrorState title="Conversation unavailable" message={historyQuery.error.message} />
          ) : (
            <div className="mb-4 flex-1 space-y-3 overflow-y-auto rounded-xl border border-border bg-surface-muted/40 p-4 text-sm max-h-[380px] min-h-[280px]">
              {displayedMessages.length === 0 ? (
                <div className="flex h-full flex-col justify-center space-y-3 py-6 text-center">
                  <p className="text-base font-semibold text-ink">
                    How can I help you today?
                  </p>
                  <p className="text-sm text-ink-muted">
                    Ask about your {trip.origin} → {trip.destination} trip or any general question.
                  </p>
                  <div className="flex flex-wrap justify-center gap-2 pt-2">
                    {quickPrompts.map((qp) => (
                      <button
                        key={qp}
                        type="button"
                        onClick={() => handleSend(qp)}
                        className="rounded-full border border-border bg-surface px-3.5 py-1.5 text-xs font-medium text-ink transition-colors hover:border-accent hover:text-accent"
                      >
                        {qp}
                      </button>
                    ))}
                  </div>
                </div>
              ) : (
                displayedMessages.map((m) => (
                  <div
                    key={m.id}
                    className={`rounded-xl px-4 py-3 leading-relaxed whitespace-pre-wrap ${
                      m.role === "user"
                        ? "ml-10 bg-accent/15 text-right font-medium text-ink"
                        : "mr-10 border border-border bg-surface text-ink"
                    }`}
                  >
                    <p>{m.content}</p>
                  </div>
                ))
              )}
              {sendMutation.isPending && (
                <div className="mr-10 rounded-xl border border-border bg-surface px-4 py-3 text-ink-muted">
                  Thinking...
                </div>
              )}
              <div ref={chatEndRef} />
            </div>
          )}

          {sendMutation.error && (
            <div className="mb-3">
              <ErrorState title="Message failed" message={sendMutation.error.message} />
            </div>
          )}

          <div className="flex gap-2">
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && handleSend()}
              disabled={sendMutation.isPending}
              placeholder="Ask anything (e.g. Best local cafes, packing list, or any question)..."
              aria-label="Ask travel and general AI assistant"
              className="flex-1 rounded-xl border border-border bg-surface px-4 py-3 text-sm text-ink focus:border-accent focus:outline-none"
            />
            <Button
              variant="primary"
              size="md"
              onClick={() => handleSend()}
              disabled={!input.trim() || sendMutation.isPending}
            >
              <Send className="h-4 w-4" />
              Send
            </Button>
          </div>
        </div>
      </div>
    </Card>
  );
}
