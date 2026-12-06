import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Bot,
  Cpu,
  FileText,
  FolderUp,
  History,
  MessageSquarePlus,
  Send,
  Sparkles,
  Trash2,
  Upload,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { getConversation, postConversationMessage } from "../../../api/trips";
import { Button } from "../../../components/ui/Button";
import { Card } from "../../../components/ui/Card";
import { ErrorState, LoadingState } from "../../../components/ui/StatusStates";
import type { ItineraryProposal, TripResponse } from "../../../types/api";

interface RagDocument {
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

type LlmChoice = "auto" | "gemini" | "groq" | "ollama";

interface AssistantPanelProps {
  trip: TripResponse;
  proposal?: ItineraryProposal | null;
  onSelectDay?: (day: number) => void;
  onSelectPlace?: (placeId: string) => void;
}

export function AssistantPanel({ trip }: AssistantPanelProps) {
  const [input, setInput] = useState("");
  const [modelChoice, setModelChoice] = useState<LlmChoice>("auto");
  const [activeThreadId, setActiveThreadId] = useState<string>("trip-main");
  const [localThreads, setLocalThreads] = useState<LocalChatThread[]>(() => {
    if (typeof window === "undefined") return [];
    try {
      const raw = window.localStorage.getItem(`tg_chat_threads_${trip.trip_id}`);
      return raw ? (JSON.parse(raw) as LocalChatThread[]) : [];
    } catch {
      return [];
    }
  });
  const [ragDocs, setRagDocs] = useState<RagDocument[]>(() => {
    if (typeof window === "undefined") return [];
    try {
      const raw = window.localStorage.getItem(`tg_rag_docs_${trip.trip_id}`);
      return raw ? (JSON.parse(raw) as RagDocument[]) : [];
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
      window.localStorage.setItem(`tg_rag_docs_${trip.trip_id}`, JSON.stringify(ragDocs));
    }
  }, [ragDocs, trip.trip_id]);

  useEffect(() => {
    if (typeof window !== "undefined") {
      window.localStorage.setItem(`tg_chat_threads_${trip.trip_id}`, JSON.stringify(localThreads));
    }
  }, [localThreads, trip.trip_id]);

  const historyQuery = useQuery({
    queryKey: ["trip-conversation", trip.trip_id],
    queryFn: () => getConversation(trip.trip_id),
  });

  const sendMutation = useMutation({
    mutationFn: async ({
      question,
      threadId,
    }: {
      question: string;
      threadId: string;
    }) => {
      const ragPrefix =
        ragDocs.length > 0
          ? `[RAG Context: ${ragDocs
              .slice(0, 4)
              .map((d) => `${d.name}: ${d.excerpt.slice(0, 180)}`)
              .join(" | ")}]\n`
          : "";
      const payloadText = `[MODEL:${modelChoice}] ${ragPrefix}${question}`;
      const res = await postConversationMessage(trip.trip_id, payloadText);
      const updated = await getConversation(trip.trip_id);
      return { res, updated, question, threadId };
    },
    onSuccess: async ({ res, updated, question, threadId }) => {
      setInput("");
      await queryClient.setQueryData(["trip-conversation", trip.trip_id], updated);
      if (threadId !== "trip-main") {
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
    const loaded: RagDocument[] = [];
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
    setRagDocs((prev) => [...prev, ...loaded].slice(0, 20));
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
    sendMutation.mutate({ question: q, threadId: activeThreadId });
  };

  const mainMessages: ChatMessageItem[] = (historyQuery.data?.messages ?? []).map((m) => ({
    id: m.id,
    role: m.role,
    content: m.content.replace(/^\[MODEL:(auto|gemini|groq|ollama)\]\s*/i, ""),
    created_at: m.created_at,
  }));

  const activeLocalThread = localThreads.find((t) => t.id === activeThreadId);
  const displayedMessages =
    activeThreadId === "trip-main" ? mainMessages : activeLocalThread?.messages ?? [];

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [displayedMessages.length]);

  const quickPrompts = [
    `Best local food & street cafes in ${trip.destination}`,
    `Create a packing checklist for ${trip.travellers} travellers`,
    "Explain how airline dynamic pricing works",
    "Suggest a 3-day budget optimization tip",
  ];

  return (
    <Card id="travel-assistant-section" className="overflow-hidden border-accent/30 p-0">
      <div className="grid min-h-[480px] lg:grid-cols-12">
        {/* Left Sidebar: History, New Chat, Model & RAG Files */}
        <aside className="flex flex-col justify-between gap-4 border-b border-border bg-stone-950/60 p-4 lg:col-span-4 lg:border-b-0 lg:border-r">
          <div className="space-y-4">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Bot className="h-4 w-4 text-accent" />
                <span className="font-display text-sm font-semibold text-ink">
                  AI Assistant & History
                </span>
              </div>
              <Button variant="primary" size="sm" onClick={handleNewChat}>
                <MessageSquarePlus className="h-3.5 w-3.5" />
                New Chat
              </Button>
            </div>

            {/* Conversation History Sidebar */}
            <div className="space-y-1.5">
              <p className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
                <History className="h-3 w-3" />
                Conversation History
              </p>
              <div className="max-h-48 space-y-1 overflow-y-auto pr-1">
                <button
                  type="button"
                  onClick={() => setActiveThreadId("trip-main")}
                  className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-xs transition-colors ${
                    activeThreadId === "trip-main"
                      ? "bg-accent/20 font-semibold text-white ring-1 ring-accent/40"
                      : "bg-surface-muted/40 text-ink-muted hover:bg-surface-muted/70 hover:text-ink"
                  }`}
                >
                  <span className="truncate">
                    {trip.origin} → {trip.destination} (Trip OS)
                  </span>
                  <span className="ml-2 shrink-0 text-[10px] opacity-75">
                    {mainMessages.length} msgs
                  </span>
                </button>

                {localThreads.map((t) => (
                  <div
                    key={t.id}
                    className={`flex items-center justify-between gap-1 rounded-lg px-3 py-2 text-xs transition-colors ${
                      activeThreadId === t.id
                        ? "bg-accent/20 font-semibold text-white ring-1 ring-accent/40"
                        : "bg-surface-muted/40 text-ink-muted hover:bg-surface-muted/70 hover:text-ink"
                    }`}
                  >
                    <button
                      type="button"
                      onClick={() => setActiveThreadId(t.id)}
                      className="min-w-0 flex-1 text-left"
                    >
                      <p className="truncate">{t.title}</p>
                      <p className="text-[10px] opacity-70">
                        {t.messages.length} msgs • {t.updatedAt}
                      </p>
                    </button>
                    <button
                      type="button"
                      aria-label="Delete chat thread"
                      onClick={() => handleDeleteThread(t.id)}
                      className="rounded p-1 text-ink-muted hover:text-rose-400"
                    >
                      <Trash2 className="h-3 w-3" />
                    </button>
                  </div>
                ))}
              </div>
            </div>

            {/* LLM Engine Selector */}
            <div className="space-y-1.5 border-t border-border pt-3">
              <label className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
                <Cpu className="h-3 w-3 text-accent" />
                AI Model Engine
              </label>
              <select
                value={modelChoice}
                onChange={(e) => setModelChoice(e.target.value as LlmChoice)}
                aria-label="Select AI Model"
                className="w-full rounded-lg border border-border bg-surface px-2.5 py-1.5 text-xs text-ink focus:border-accent focus:outline-none"
              >
                <option value="auto">Auto (Gemini / Groq / Ollama)</option>
                <option value="gemini">Gemini 2.5 Flash</option>
                <option value="groq">Groq Llama 3.3 70B</option>
                <option value="ollama">Ollama Local</option>
              </select>
            </div>
          </div>

          {/* RAG File & Folder Upload */}
          <div className="space-y-2 border-t border-border pt-3">
            <div className="flex items-center justify-between gap-2">
              <span className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
                RAG Knowledge Files ({ragDocs.length})
              </span>
            </div>
            <div className="flex flex-wrap gap-1.5">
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
                <Upload className="h-3 w-3" />
                Upload File
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => folderInputRef.current?.click()}
              >
                <FolderUp className="h-3 w-3" />
                Upload Folder
              </Button>
            </div>
            {ragDocs.length > 0 && (
              <div className="flex max-h-20 flex-wrap gap-1.5 overflow-y-auto pt-1">
                {ragDocs.map((doc) => (
                  <span
                    key={doc.id}
                    className="inline-flex items-center gap-1 rounded-full border border-border bg-surface px-2 py-0.5 text-[11px] text-ink"
                  >
                    <FileText className="h-3 w-3 text-accent" />
                    <span className="max-w-[120px] truncate">{doc.name}</span>
                    <button
                      type="button"
                      aria-label={`Remove ${doc.name}`}
                      onClick={() => setRagDocs((prev) => prev.filter((d) => d.id !== doc.id))}
                      className="text-ink-muted hover:text-rose-400"
                    >
                      <Trash2 className="h-2.5 w-2.5" />
                    </button>
                  </span>
                ))}
              </div>
            )}
          </div>
        </aside>

        {/* Right Main Chat Area */}
        <div className="flex flex-col justify-between p-4 lg:col-span-8">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-border pb-3">
            <div>
              <h3 className="flex items-center gap-2 font-display text-base font-semibold text-ink">
                <Sparkles className="h-4 w-4 text-accent" />
                {activeThreadId === "trip-main"
                  ? `Travel-Genie AI Assistant (${trip.origin} → ${trip.destination})`
                  : activeLocalThread?.title ?? "AI Chat"}
              </h3>
              <p className="text-xs text-ink-muted">
                Ask anything — trip planning, local tips, general knowledge, coding, or uploaded docs.
              </p>
            </div>
            <span className="rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-[11px] font-medium text-emerald-300">
              {modelChoice.toUpperCase()} • ChatGPT Mode
            </span>
          </div>

          {historyQuery.isLoading && activeThreadId === "trip-main" ? (
            <LoadingState message="Loading conversation history..." />
          ) : historyQuery.error && activeThreadId === "trip-main" ? (
            <ErrorState title="Conversation unavailable" message={historyQuery.error.message} />
          ) : (
            <div className="mb-3 flex-1 space-y-3 overflow-y-auto rounded-xl border border-border bg-surface/60 p-3 text-xs max-h-[320px] min-h-[240px]">
              {displayedMessages.length === 0 ? (
                <div className="flex h-full flex-col justify-center space-y-3 py-4 text-center">
                  <p className="text-sm font-medium text-ink">
                    How can I help you today?
                  </p>
                  <p className="text-xs text-ink-muted">
                    I have your {trip.origin} → {trip.destination} trip context loaded, and I can also answer any general question like ChatGPT.
                  </p>
                  <div className="flex flex-wrap justify-center gap-1.5 pt-1">
                    {quickPrompts.map((qp) => (
                      <button
                        key={qp}
                        type="button"
                        onClick={() => handleSend(qp)}
                        className="rounded-full border border-white/15 bg-white/5 px-3 py-1 text-[11px] text-ink-muted transition-colors hover:border-accent/50 hover:text-ink"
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
                    className={`rounded-xl px-3.5 py-2.5 leading-relaxed whitespace-pre-wrap ${
                      m.role === "user"
                        ? "ml-10 bg-accent/15 text-right font-medium text-ink"
                        : "mr-10 bg-surface-muted/70 text-ink"
                    }`}
                  >
                    <p>{m.content}</p>
                  </div>
                ))
              )}
              {sendMutation.isPending && (
                <div className="mr-10 rounded-xl bg-surface-muted/70 px-3.5 py-2.5 text-ink-muted">
                  Thinking...
                </div>
              )}
              <div ref={chatEndRef} />
            </div>
          )}

          {sendMutation.error && (
            <div className="mb-2">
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
              placeholder="Ask anything (e.g. Best Hyderabadi biryani spots, write a Python script, packing list)..."
              aria-label="Ask travel and general AI assistant"
              className="flex-1 rounded-xl border border-border bg-surface px-3.5 py-2.5 text-xs text-ink focus:border-accent focus:outline-none"
            />
            <Button
              variant="primary"
              size="sm"
              onClick={() => handleSend()}
              disabled={!input.trim() || sendMutation.isPending}
            >
              <Send className="h-3.5 w-3.5" />
              Send
            </Button>
          </div>
        </div>
      </div>
    </Card>
  );
}
