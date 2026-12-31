import {
  GoogleGenAI,
  InteractionWebRTCTransport,
  type InteractionWebRTCConnection,
} from "@google/genai";
import { useQueryClient } from "@tanstack/react-query";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { setTripToken } from "../../api/client";
import { useI18n, type LanguageCode } from "../../i18n/translations";
import {
  closeChitraguptSession,
  confirmChitraguptAction,
  createChitraguptSession,
  executeChitraguptCommand,
  executeChitraguptTool,
  streamChitraguptCommand,
  syncChitraguptTranscript,
} from "./api/chitraguptApi";
import {
  derivePageName,
  sanitizeScreenState,
  verifyExpectedScreenState,
  type LiveScreenState,
} from "./screenState";
import type {
  ChitraguptEmotionInfo,
  ChitraguptOlaRidePayload,
  ChitraguptPendingConfirmation,
  ChitraguptPlanDraft,
  ChitraguptSessionResponse,
  ChitraguptState,
  ChitraguptThinkingInfo,
  ChitraguptToolActivity,
  ChitraguptTranscriptItem,
  ChitraguptUIAction,
} from "./types";

function persistPlanDraftSelections(draft?: ChitraguptPlanDraft | null) {
  if (!draft || typeof window === "undefined") return;
  if (draft.intercity_mode) window.localStorage.setItem("tg_intercity_mode", draft.intercity_mode);
  if (draft.day_places) window.localStorage.setItem("tg_day_places", JSON.stringify(draft.day_places));
  if (draft.hotel_budget != null) window.localStorage.setItem("tg_hotel_budget", String(draft.hotel_budget));
  if (draft.food_budget != null) window.localStorage.setItem("tg_food_budget", String(draft.food_budget));
  if (draft.misc_budget != null) window.localStorage.setItem("tg_misc_budget", String(draft.misc_budget));
  if (draft.nights != null) window.localStorage.setItem("tg_nights", String(draft.nights));
  if (draft.selected_transport) {
    window.localStorage.setItem("tg_selected_transport", JSON.stringify(draft.selected_transport));
  }
  if (draft.selected_hotel) {
    window.localStorage.setItem("tg_selected_hotel", JSON.stringify(draft.selected_hotel));
  }
}

interface ChitraguptContextValue {
  state: ChitraguptState;
  isExpanded: boolean;
  setIsExpanded: (v: boolean) => void;
  audioLevel: number;
  isMuted: boolean;
  toggleMute: () => void;
  liveSupported: boolean;
  errorMessage: string | null;
  degradedReason: string | null;
  session: ChitraguptSessionResponse | null;
  transcripts: ChitraguptTranscriptItem[];
  liveAssistantBuffer: string;
  toolActivity: ChitraguptToolActivity[];
  pendingConfirmation: ChitraguptPendingConfirmation | null;
  planDraft: ChitraguptPlanDraft | null;
  discoverCitySelection: { origin: string; destination: string; launching: boolean; rev: number } | null;
  autoFillPlacesNonce: number;
  downloadPlanNonce: number;
  activeDayCommand: { day: number; rev: number } | null;
  activePlaceCommand: { placeId: string; day?: number | null; rev: number } | null;
  olaRideCommand: (ChitraguptOlaRidePayload & { rev: number }) | null;
  brainProvider: string | null;
  lastEmotion: ChitraguptEmotionInfo | null;
  thinkingInfo: ChitraguptThinkingInfo | null;
  recalledMemoriesCount: number;
  lastEngine: string | null;
  activeTripId: string | null;
  screenState: LiveScreenState;
  reportScreenState: (patch: Partial<LiveScreenState>) => void;
  lastUIControlEvent: { id: number; action: ChitraguptUIAction } | null;
  startVoiceSession: () => Promise<void>;
  stopVoiceSession: () => Promise<void>;
  interruptAssistant: () => void;
  sendText: (text: string) => Promise<void>;
  resolveConfirmation: (action: "confirm" | "cancel") => Promise<void>;
  clearError: () => void;
}

const ChitraguptContext = createContext<ChitraguptContextValue | null>(null);

function makeId(prefix: string): string {
  return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

export function ChitraguptProvider({ children }: { children: ReactNode }) {
  const location = useLocation();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { lang, setLang } = useI18n();

  // Strictly bind activeTripId ONLY to the current URL (/trips/:tripId).
  // Never leak localStorage["tg_last_trip_id"] onto Discover OS (/) or Plan & Launch (/plan)!
  const tripMatch = location.pathname.match(/^\/trips\/([^/]+)/);
  const activeTripId = tripMatch?.[1] ?? null;

  const [state, setState] = useState<ChitraguptState>("disconnected");
  const [isExpanded, setIsExpanded] = useState(false);
  const [audioLevel, setAudioLevel] = useState(0);
  const [isMuted, setIsMuted] = useState(false);
  const [liveSupported, setLiveSupported] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [degradedReason, setDegradedReason] = useState<string | null>(null);
  const [session, setSession] = useState<ChitraguptSessionResponse | null>(null);
  const [transcripts, setTranscripts] = useState<ChitraguptTranscriptItem[]>([]);
  const [liveAssistantBuffer, setLiveAssistantBuffer] = useState("");
  const [toolActivity, setToolActivity] = useState<ChitraguptToolActivity[]>([]);
  const [pendingConfirmation, setPendingConfirmation] =
    useState<ChitraguptPendingConfirmation | null>(null);
  const [planDraft, setPlanDraft] = useState<ChitraguptPlanDraft | null>(null);
  const [discoverCitySelection, setDiscoverCitySelection] = useState<{
    origin: string;
    destination: string;
    launching: boolean;
    rev: number;
  } | null>(null);
  const [autoFillPlacesNonce, setAutoFillPlacesNonce] = useState(0);
  const [downloadPlanNonce, setDownloadPlanNonce] = useState(0);
  const [activeDayCommand, setActiveDayCommand] = useState<{ day: number; rev: number } | null>(null);
  const [activePlaceCommand, setActivePlaceCommand] = useState<{
    placeId: string;
    day?: number | null;
    rev: number;
  } | null>(null);
  const [olaRideCommand, setOlaRideCommand] = useState<
    (ChitraguptOlaRidePayload & { rev: number }) | null
  >(null);
  const [brainProvider, setBrainProvider] = useState<string | null>(null);
  const [lastEmotion, setLastEmotion] = useState<ChitraguptEmotionInfo | null>(null);
  const [thinkingInfo, setThinkingInfo] = useState<ChitraguptThinkingInfo | null>(null);
  const [recalledMemoriesCount, setRecalledMemoriesCount] = useState<number>(0);
  const [lastEngine, setLastEngine] = useState<string | null>(null);
  const [screenState, setScreenState] = useState<LiveScreenState>(() => ({
    page: derivePageName(location.pathname),
    route: location.pathname + location.search,
    language_code: lang,
    active_trip_id: activeTripId,
    updated_at: Date.now(),
  }));
  const [lastUIControlEvent, setLastUIControlEvent] = useState<{
    id: number;
    action: ChitraguptUIAction;
  } | null>(null);

  const screenStateRef = useRef<LiveScreenState>(screenState);
  const lastDraftRevRef = useRef<number>(0);
  const discoverLaunchTimerRef = useRef<number | null>(null);
  const screenPushTimerRef = useRef<number | null>(null);
  const lastPushedScreenJsonRef = useRef<string>("");
  const uiEventSeqRef = useRef<number>(0);

  const reportScreenState = useCallback((patch: Partial<LiveScreenState>) => {
    const cleanPatch = sanitizeScreenState(patch as Record<string, unknown>) as Partial<LiveScreenState>;
    setScreenState((prev) => {
      let changed = false;
      for (const [k, v] of Object.entries(cleanPatch)) {
        const prevVal = (prev as unknown as Record<string, unknown>)[k];
        if (JSON.stringify(prevVal) !== JSON.stringify(v)) {
          changed = true;
          break;
        }
      }
      if (!changed) return prev;
      const next: LiveScreenState = {
        ...prev,
        ...cleanPatch,
        updated_at: Date.now(),
      };
      screenStateRef.current = next;
      return next;
    });
  }, []);

  // Keep route/page/language/trip_id continuously synced in LiveScreenState
  useEffect(() => {
    const nextPage = derivePageName(location.pathname);
    reportScreenState({
      page: nextPage,
      route: location.pathname + location.search,
      language_code: lang,
      active_trip_id: activeTripId,
    });
  }, [activeTripId, lang, location.pathname, location.search, reportScreenState]);

  const bumpDraft = useCallback((draft: ChitraguptPlanDraft): ChitraguptPlanDraft => {
    const nextRev = Math.max(Date.now(), lastDraftRevRef.current + 1);
    lastDraftRevRef.current = nextRev;
    return { ...draft, _rev: nextRev };
  }, []);

  const sessionRef = useRef<ChitraguptSessionResponse | null>(null);
  const commandSessionRef = useRef<{ sessionId: string; sessionToken: string } | null>(null);
  const connectionRef = useRef<InteractionWebRTCConnection | null>(null);
  const localStreamRef = useRef<MediaStream | null>(null);
  const remoteAudioRef = useRef<HTMLAudioElement | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const analyserRafRef = useRef<number>(0);
  const assistantBufRef = useRef<string>("");
  const stateRef = useRef<ChitraguptState>("disconnected");
  const reconnectAttemptsRef = useRef<number>(0);
  const mountedRef = useRef<boolean>(true);

  useEffect(() => {
    stateRef.current = state;
  }, [state]);

  useEffect(() => {
    sessionRef.current = session;
  }, [session]);

  const stopAudioMonitoring = useCallback(() => {
    if (analyserRafRef.current) {
      window.cancelAnimationFrame(analyserRafRef.current);
      analyserRafRef.current = 0;
    }
    if (audioCtxRef.current) {
      void audioCtxRef.current.close().catch(() => undefined);
      audioCtxRef.current = null;
    }
    setAudioLevel(0);
  }, []);

  const releaseLocalMedia = useCallback(() => {
    stopAudioMonitoring();
    if (localStreamRef.current) {
      for (const track of localStreamRef.current.getTracks()) {
        track.stop();
      }
      localStreamRef.current = null;
    }
  }, [stopAudioMonitoring]);

  const applyUIAction = useCallback(
    (action?: ChitraguptUIAction | null) => {
      if (!action || action.type === "none") return;
      if (discoverLaunchTimerRef.current != null && (action.type === "select_discover_cities" || action.type === "update_plan_draft" || action.type === "patch_screen_form" || action.type === "set_planning_mode")) {
        window.clearTimeout(discoverLaunchTimerRef.current);
        discoverLaunchTimerRef.current = null;
      }

      if (action.type === "select_discover_cities" && action.origin && action.destination) {
        if (action.plan_draft) {
          const bumped = bumpDraft(action.plan_draft);
          setPlanDraft(bumped);
          persistPlanDraftSelections(bumped);
        }
        const orig = action.origin;
        const dest = action.destination;
        const rev = Math.max(Date.now(), lastDraftRevRef.current + 1);
        lastDraftRevRef.current = rev;
        const alreadyOnPlan = location.pathname.startsWith("/plan");
        if (alreadyOnPlan) {
          setDiscoverCitySelection({ origin: orig, destination: dest, launching: false, rev });
          navigate(`/plan?origin=${encodeURIComponent(orig)}&destination=${encodeURIComponent(dest)}`, {
            replace: true,
          });
        } else {
          setDiscoverCitySelection({ origin: orig, destination: dest, launching: action.auto_launch !== false, rev });
          navigate(`/?origin=${encodeURIComponent(orig)}&destination=${encodeURIComponent(dest)}`);
          if (action.auto_launch !== false) {
            discoverLaunchTimerRef.current = window.setTimeout(() => {
              discoverLaunchTimerRef.current = null;
              setDiscoverCitySelection((prev) => (prev?.rev === rev ? { ...prev, launching: false } : prev));
              navigate(`/plan?origin=${encodeURIComponent(orig)}&destination=${encodeURIComponent(dest)}`);
            }, 350);
          }
        }
      } else if (action.type === "set_language") {
        const code = String(action.payload?.language_code ?? "").trim() as LanguageCode;
        if (code) {
          setLang(code);
          reportScreenState({ language_code: code });
        }
      } else if (
        action.type === "set_planning_mode" ||
        action.type === "set_multi_city_stops" ||
        action.type === "select_ui_option" ||
        action.type === "patch_screen_form" ||
        action.type === "trigger_ui_control"
      ) {
        if (action.path && action.path !== location.pathname + location.search) {
          navigate(action.path);
        }
        if (action.type === "patch_screen_form" && action.payload) {
          const fk = String(action.payload.field ?? "");
          const fv = action.payload.value;
          if (fk === "origin" || fk === "destination") {
            setPlanDraft((prev) => bumpDraft({ ...(prev ?? {}), [fk]: String(fv ?? "") }));
          } else if (fk === "selected_day" && fv != null) {
            setActiveDayCommand({ day: Math.max(1, Number(fv)), rev: Date.now() });
          } else if (fk === "ola_drop" || fk === "ola_pickup" || fk === "ola_category" || fk === "ola_when") {
            const keyMap: Record<string, keyof ChitraguptOlaRidePayload> = {
              ola_drop: "drop_name",
              ola_pickup: "pickup_name",
              ola_category: "category",
              ola_when: "when",
            };
            const mapped = keyMap[fk];
            if (mapped) {
              setOlaRideCommand((prev) => ({
                ...(prev ?? {}),
                [mapped]: fv,
                confirmed: false,
                focus: true,
                rev: Date.now(),
              }));
            }
          }
        }
        if (action.type === "trigger_ui_control") {
          const ctrl = String(action.payload?.control ?? "");
          if (ctrl === "auto_fill_places") setAutoFillPlacesNonce((n) => n + 1);
          if (ctrl === "download_plan") setDownloadPlanNonce((n) => n + 1);
        }
        uiEventSeqRef.current += 1;
        setLastUIControlEvent({ id: uiEventSeqRef.current, action });
      } else if (action.type === "trigger_auto_fill_places") {
        if (action.plan_draft) {
          const bumped = bumpDraft(action.plan_draft);
          setPlanDraft(bumped);
          persistPlanDraftSelections(bumped);
        }
        setAutoFillPlacesNonce((n) => n + 1);
      } else if (action.type === "download_plan") {
        if (action.plan_draft) {
          setPlanDraft(bumpDraft(action.plan_draft));
        }
        setDownloadPlanNonce((n) => n + 1);
      } else if (action.type === "update_plan_draft" && action.plan_draft) {
        const bumped = bumpDraft(action.plan_draft);
        setPlanDraft(bumped);
        persistPlanDraftSelections(bumped);
        if (action.path) {
          navigate(action.path, { replace: location.pathname.startsWith("/plan") });
        }
      } else if (action.type === "bind_trip" && action.trip_id) {
        if (action.plan_draft) {
          const bumped = bumpDraft(action.plan_draft);
          setPlanDraft(bumped);
          persistPlanDraftSelections(bumped);
        }
        if (action.trip_access_token) {
          setTripToken(action.trip_id, action.trip_access_token);
        }
        if (typeof window !== "undefined") {
          window.localStorage.setItem("tg_last_trip_id", action.trip_id);
        }
        if (action.path) {
          navigate(action.path);
        }
      } else if (action.type === "highlight_day" && action.day != null) {
        const dayNum = Math.max(1, Number(action.day));
        setActiveDayCommand({ day: dayNum, rev: Date.now() });
        if (action.path) {
          navigate(action.path);
        } else if (activeTripId && !location.pathname.includes("/itinerary")) {
          navigate(`/trips/${activeTripId}/itinerary`);
        }
      } else if (action.type === "highlight_place" && action.place_id) {
        setActivePlaceCommand({
          placeId: String(action.place_id),
          day: action.day ?? null,
          rev: Date.now(),
        });
        if (action.path) {
          navigate(action.path);
        } else if (activeTripId && !location.pathname.includes("/itinerary")) {
          navigate(`/trips/${activeTripId}/itinerary`);
        }
      } else if (action.type === "set_ola_ride" && action.ola_ride) {
        setOlaRideCommand({ ...action.ola_ride, confirmed: false, rev: Date.now() });
        if (action.path) {
          navigate(action.path);
        } else if (activeTripId) {
          navigate(`/trips/${activeTripId}/mobility`);
        }
      } else if (action.type === "open_ola_url" && action.ola_ride) {
        setOlaRideCommand({ ...action.ola_ride, confirmed: true, rev: Date.now() });
        if (action.ola_ride.booking_url && typeof window !== "undefined") {
          window.open(action.ola_ride.booking_url, "_blank", "noopener,noreferrer");
        }
      } else if (action.type === "navigate" && action.path) {
        navigate(action.path);
      }
      if (action.query_keys?.length) {
        for (const k of action.query_keys) {
          void queryClient.invalidateQueries({ queryKey: [k] });
        }
      }
    },
    [activeTripId, bumpDraft, location.pathname, location.search, navigate, queryClient, reportScreenState, setLang]
  );

  const appendTranscript = useCallback(
    (role: "user" | "assistant", content: string, source: "voice" | "text", skipSync = false) => {
      const clean = content.trim();
      if (!clean) return;
      setTranscripts((prev) => [
        ...prev.slice(-60),
        {
          id: makeId(role),
          role,
          content: clean,
          source,
          timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        },
      ]);
      if (skipSync) return;
      const sess = sessionRef.current;
      const tid = sess?.trip_id ?? activeTripId;
      if (sess && tid) {
        void syncChitraguptTranscript(sess.session_access_token, {
          session_id: sess.session_id,
          trip_id: tid,
          role,
          content: clean,
          source,
          language_code: lang,
          idempotency_key: makeId(`tr-${role}`),
        })
          .then(() => queryClient.invalidateQueries({ queryKey: ["trip-conversation", tid] }))
          .catch(() => undefined);
      }
    },
    [activeTripId, lang, queryClient]
  );

  const stopVoiceSession = useCallback(async () => {
    const conn = connectionRef.current;
    connectionRef.current = null;
    if (conn) {
      try {
        await conn.cancel();
      } catch {
        try {
          conn.detach();
        } catch {
          // ignore
        }
      }
    }
    releaseLocalMedia();
    const sess = sessionRef.current;
    if (sess) {
      try {
        await closeChitraguptSession(sess.session_id, sess.session_access_token);
      } catch {
        // ignore
      }
    }
    sessionRef.current = null;
    setSession(null);
    setLiveAssistantBuffer("");
    assistantBufRef.current = "";
    setState("disconnected");
  }, [releaseLocalMedia]);

  const startAudioAnalyser = useCallback((micStream: MediaStream, audioEl: HTMLAudioElement | null) => {
    try {
      const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      const ctx = new AudioCtx();
      audioCtxRef.current = ctx;

      const micAnalyser = ctx.createAnalyser();
      micAnalyser.fftSize = 64;
      const micSource = ctx.createMediaStreamSource(micStream);
      micSource.connect(micAnalyser);
      const micData = new Uint8Array(micAnalyser.frequencyBinCount);

      let outAnalyser: AnalyserNode | null = null;
      let outData: Uint8Array<ArrayBuffer> | null = null;
      if (audioEl && audioEl.srcObject instanceof MediaStream) {
        outAnalyser = ctx.createAnalyser();
        outAnalyser.fftSize = 64;
        const outSource = ctx.createMediaStreamSource(audioEl.srcObject);
        outSource.connect(outAnalyser);
        outData = new Uint8Array(outAnalyser.frequencyBinCount);
      }

      const tick = () => {
        const current = stateRef.current;
        const activeAnalyser = current === "speaking" && outAnalyser ? outAnalyser : micAnalyser;
        const buf = current === "speaking" && outData ? outData : micData;
        activeAnalyser.getByteFrequencyData(buf);
        let sum = 0;
        for (let i = 0; i < buf.length; i++) sum += buf[i] ?? 0;
        const avg = buf.length > 0 ? sum / (buf.length * 180) : 0;
        setAudioLevel(Math.min(1, avg));
        analyserRafRef.current = window.requestAnimationFrame(tick);
      };
      analyserRafRef.current = window.requestAnimationFrame(tick);
    } catch {
      // ignore if browser blocks AudioContext
    }
  }, []);

  const handleServerEvent = useCallback(
    async (event: Record<string, unknown>, conn: InteractionWebRTCConnection, sess: ChitraguptSessionResponse) => {
      const evType = String(event.event_type ?? event.type ?? "");

      if (evType === "output.audio.start") {
        setState("speaking");
      } else if (evType === "output.audio.stop") {
        if (stateRef.current === "speaking") setState("listening");
      } else if (evType === "output.interrupted") {
        if (assistantBufRef.current.trim()) {
          appendTranscript("assistant", assistantBufRef.current, "voice");
          assistantBufRef.current = "";
          setLiveAssistantBuffer("");
        }
        setState("interrupted");
        window.setTimeout(() => {
          if (stateRef.current === "interrupted" && connectionRef.current) {
            setState("listening");
          }
        }, 450);
      } else if (evType === "output.transcript.delta") {
        const delta = String((event as { delta?: string; text?: string }).delta ?? (event as { text?: string }).text ?? "");
        if (delta) {
          assistantBufRef.current += delta;
          setLiveAssistantBuffer(assistantBufRef.current);
        }
      } else if (evType === "output.transcript.stop") {
        if (assistantBufRef.current.trim()) {
          appendTranscript("assistant", assistantBufRef.current, "voice");
          assistantBufRef.current = "";
          setLiveAssistantBuffer("");
        }
      } else if (evType === "input.transcript" || evType === "input_transcription") {
        const txt = String((event as { text?: string }).text ?? "");
        if (txt.trim()) appendTranscript("user", txt, "voice");
      } else if (evType === "function_call" || event.function_call) {
        const fc = (event.function_call as Record<string, unknown>) ?? event;
        const callId = String(fc.id ?? fc.call_id ?? makeId("call"));
        const name = String(fc.name ?? "");
        const args = (fc.arguments ?? fc.args ?? {}) as Record<string, unknown>;
        if (!name) return;

        setState("executing_task");
        const actId = makeId("act");
        setToolActivity((prev) => [
          { id: actId, toolName: name, status: "running", summary: `Running ${name.replace(/_/g, " ")}...`, timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) },
          ...prev.slice(0, 14),
        ]);

        try {
          const res = await executeChitraguptTool(sess.session_access_token, {
            session_id: sess.session_id,
            tool_call_id: callId,
            tool_name: name,
            arguments: args,
            trip_id: sess.trip_id ?? activeTripId,
            idempotency_key: `live-${callId}`,
            screen_state: sanitizeScreenState(screenStateRef.current as unknown as Record<string, unknown>),
          });
          setToolActivity((prev) =>
            prev.map((a) =>
              a.id === actId
                ? {
                    ...a,
                    status: res.status,
                    summary: res.error ?? res.confirmation_prompt ?? `${name.replace(/_/g, " ")} ${res.status}`,
                  }
                : a
            )
          );
          let verification = { ui_verified: true, ui_mismatch: [] as string[] };
          if (res.status === "awaiting_confirmation" && res.confirmation_token) {
            setPendingConfirmation({
              auditId: res.audit_id,
              toolCallId: callId,
              toolName: name,
              prompt: res.confirmation_prompt ?? `Confirm ${name}?`,
              summary: res.confirmation_summary ?? {},
              confirmationToken: res.confirmation_token,
            });
            setState("waiting_confirmation");
          } else {
            applyUIAction(res.ui_action);
            if (res.ui_action?.expected_screen_state) {
              // Wait 2 animation frames for React state + DOM effects to commit before verifying!
              await new Promise<void>((resolve) =>
                window.requestAnimationFrame(() => window.requestAnimationFrame(() => resolve()))
              );
              verification = verifyExpectedScreenState(
                screenStateRef.current,
                res.ui_action.expected_screen_state
              );
            }
            if (stateRef.current === "executing_task") setState("listening");
          }
          await conn.send({
            event_type: "function_result",
            call_id: callId,
            name,
            is_error: res.status === "failed" || res.status === "blocked",
            result: {
              ...res.result,
              ui_verified: verification.ui_verified,
              ui_mismatch: verification.ui_mismatch,
              screen_after: sanitizeScreenState(screenStateRef.current as unknown as Record<string, unknown>),
            },
          });
        } catch (err) {
          const msg = err instanceof Error ? err.message : "Tool execution failed";
          setToolActivity((prev) =>
            prev.map((a) => (a.id === actId ? { ...a, status: "failed", summary: msg } : a))
          );
          await conn.send({
            event_type: "function_result",
            call_id: callId,
            name,
            is_error: true,
            result: { error: msg },
          });
          setState("listening");
        }
      } else if (evType === "interaction_status" || evType === "interaction.status") {
        const statusVal = String((event as { status?: string; interaction_status?: string }).status ?? (event as { interaction_status?: string }).interaction_status ?? "").toUpperCase();
        if (statusVal === "IN_PROGRESS") {
          setState((prev) => (prev === "speaking" || prev === "waiting_confirmation" ? prev : "executing_task"));
        } else if (statusVal === "IDLE") {
          setState((prev) => (prev === "executing_task" || prev === "processing" ? "listening" : prev));
        }
      } else if (evType === "interaction.requires_reconnection") {
        setState("reconnecting");
      } else if (evType === "error") {
        const msg = String((event as { message?: string; error?: { message?: string } }).message ?? (event as { error?: { message?: string } }).error?.message ?? "Voice session error");
        setErrorMessage(msg);
        setState("error");
      }
    },
    [activeTripId, appendTranscript, applyUIAction]
  );

  const startVoiceSession = useCallback(async () => {
    if (stateRef.current === "connecting" || connectionRef.current) return;
    setErrorMessage(null);
    setDegradedReason(null);
    setIsExpanded(true);
    setState("connecting");

    try {
      const sess = await createChitraguptSession({
        trip_id: activeTripId,
        language_code: lang,
        current_page: location.pathname,
        origin: screenStateRef.current.origin ?? undefined,
        destination: screenStateRef.current.destination ?? undefined,
        screen_state: sanitizeScreenState(screenStateRef.current as unknown as Record<string, unknown>),
      });
      setSession(sess);
      sessionRef.current = sess;
      setLiveSupported(sess.live_supported);

      if (!sess.live_supported || !sess.client_token || !sess.interaction_id) {
        setDegradedReason(
          sess.degraded_reason ?? "Live audio unavailable. Text assistant mode is active."
        );
        setState("error");
        setErrorMessage(
          sess.degraded_reason ?? "Gemini Live 1 voice is currently unavailable. Use text below."
        );
        return;
      }

      if (!navigator.mediaDevices?.getUserMedia) {
        setDegradedReason("Microphone access is not supported in this browser. Text mode is active.");
        setState("error");
        setErrorMessage("Microphone API unavailable in this browser.");
        return;
      }

      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      localStreamRef.current = stream;

      if (!remoteAudioRef.current) {
        const audio = document.createElement("audio");
        audio.autoplay = true;
        audio.setAttribute("playsinline", "true");
        audio.style.display = "none";
        document.body.appendChild(audio);
        remoteAudioRef.current = audio;
      }

      const transport = new InteractionWebRTCTransport({
        mediaStream: stream,
        audioElement: remoteAudioRef.current,
      });

      const clientAi = new GoogleGenAI({
        apiKey: sess.client_token,
        httpOptions: { apiVersion: "v1beta" },
      });

      const conn = await clientAi.interactions.connect(sess.interaction_id, {
        transport,
        api_version: "v1beta",
      });
      connectionRef.current = conn;
      reconnectAttemptsRef.current = 0;
      setState("listening");
      startAudioAnalyser(stream, remoteAudioRef.current);

      void (async () => {
        try {
          for await (const ev of conn.receive()) {
            if (!mountedRef.current) break;
            await handleServerEvent(ev as Record<string, unknown>, conn, sess);
          }
        } catch (err) {
          if (mountedRef.current && connectionRef.current === conn) {
            setErrorMessage(err instanceof Error ? err.message : "Live voice stream ended.");
            setState("error");
          }
        } finally {
          if (connectionRef.current === conn) {
            connectionRef.current = null;
            releaseLocalMedia();
            if (stateRef.current !== "error") {
              setState("disconnected");
            }
          }
        }
      })();
    } catch (err) {
      releaseLocalMedia();
      setErrorMessage(
        err instanceof Error ? err.message : "Could not start Chitragupt voice session."
      );
      setState("error");
    }
  }, [activeTripId, handleServerEvent, lang, location.pathname, releaseLocalMedia, startAudioAnalyser]);

  const interruptAssistant = useCallback(() => {
    const conn = connectionRef.current;
    if (conn) {
      void conn.send({ event_type: "input.audio.activity_start" }).catch(() => undefined);
    }
    if (assistantBufRef.current.trim()) {
      appendTranscript("assistant", assistantBufRef.current, "voice");
      assistantBufRef.current = "";
      setLiveAssistantBuffer("");
    }
    setState(conn ? "listening" : "disconnected");
  }, [appendTranscript]);

  const toggleMute = useCallback(() => {
    const stream = localStreamRef.current;
    if (!stream) return;
    setIsMuted((prev) => {
      const next = !prev;
      for (const track of stream.getAudioTracks()) {
        track.enabled = !next;
      }
      return next;
    });
  }, []);

  const sendText = useCallback(
    async (text: string) => {
      const q = text.trim();
      if (!q) return;
      setErrorMessage(null);

      const conn = connectionRef.current;
      if (conn) {
        appendTranscript("user", q, "text");
        setState("processing");
        try {
          await conn.send(q);
          return;
        } catch {
          // fall through to autonomous command endpoint
        }
      }

      // Autonomous multi-step command engine with zero-refresh SSE streaming (falls back to JSON endpoint)
      appendTranscript("user", q, "text", true);
      setState("executing_task");
      try {
        const liveSess = sessionRef.current;
        const cmdSess = commandSessionRef.current;
        const cmdPayload = {
          text: q,
          session_id: liveSess?.session_id ?? cmdSess?.sessionId ?? null,
          trip_id: activeTripId,
          current_page: location.pathname,
          language_code: lang,
          origin: screenStateRef.current.origin ?? undefined,
          destination: screenStateRef.current.destination ?? undefined,
          source: "text" as const,
          screen_state: sanitizeScreenState(screenStateRef.current as unknown as Record<string, unknown>),
        };
        const tok = liveSess?.session_access_token ?? cmdSess?.sessionToken ?? null;
        let streamedTools = false;
        let streamedActions = false;

        let res;
        try {
          res = await streamChitraguptCommand(cmdPayload, tok, {
            onStage: (st) => {
              setState("executing_task");
              const sObj = st as unknown as Partial<ChitraguptThinkingInfo>;
              if (sObj.thinking_level && sObj.ui_label) {
                setThinkingInfo({
                  thinking_level: sObj.thinking_level,
                  task_type: sObj.task_type ?? "general",
                  ui_label: sObj.ui_label,
                  status: "processing",
                });
              }
            },
            onTool: (t) => {
              streamedTools = true;
              const ts = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
              setToolActivity((prev) => [
                {
                  id: t.audit_id || makeId("cmd"),
                  toolName: t.tool_name,
                  status: (
                    t.status === "awaiting_confirmation" ||
                    t.status === "failed" ||
                    t.status === "blocked"
                      ? t.status
                      : "succeeded"
                  ) as ChitraguptToolActivity["status"],
                  summary: t.summary,
                  timestamp: ts,
                },
                ...prev,
              ].slice(0, 18));
            },
            onUIAction: (act) => {
              streamedActions = true;
              applyUIAction(act);
            },
          });
        } catch {
          res = await executeChitraguptCommand(cmdPayload, tok);
        }

        commandSessionRef.current = {
          sessionId: res.session_id,
          sessionToken: res.session_access_token,
        };
        setLastEmotion(res.emotion);
        if (res.brain_provider) setBrainProvider(res.brain_provider);
        if (res.thinking) setThinkingInfo(res.thinking);
        setRecalledMemoriesCount(res.recalled_memories_count);
        setLastEngine(res.engine);
        if (res.plan_draft && Object.keys(res.plan_draft).length > 0) {
          const bumped = bumpDraft(res.plan_draft);
          setPlanDraft(bumped);
          persistPlanDraftSelections(bumped);
        }

        if (!streamedTools && res.executed_tools.length > 0) {
          const ts = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
          setToolActivity((prev) => [
            ...res.executed_tools.map((t) => ({
              id: t.audit_id || makeId("cmd"),
              toolName: t.tool_name,
              status: (
                t.status === "awaiting_confirmation" ||
                t.status === "failed" ||
                t.status === "blocked"
                  ? t.status
                  : "succeeded"
              ) as ChitraguptToolActivity["status"],
              summary: t.summary,
              timestamp: ts,
            })),
            ...prev,
          ].slice(0, 18));
        }

        if (!streamedActions) {
          for (const act of res.ui_actions) {
            applyUIAction(act);
          }
        }

        const effectiveTripId = res.trip_id ?? activeTripId;
        if (effectiveTripId) {
          for (const k of ["trip", "trip-itinerary", "trip-transport", "trip-hotels", "trip-restaurants", "trip-conversation"]) {
            void queryClient.invalidateQueries({ queryKey: [k, effectiveTripId] });
          }
        }

        appendTranscript("assistant", res.reply, "text", true);

        if (res.pending_confirmation) {
          setPendingConfirmation(res.pending_confirmation);
          setState("waiting_confirmation");
        } else {
          setState(connectionRef.current ? "listening" : "disconnected");
        }
      } catch (err) {
        setErrorMessage(err instanceof Error ? err.message : "Failed to execute command.");
        setState("error");
      }
    },
    [activeTripId, appendTranscript, applyUIAction, lang, location.pathname, queryClient]
  );

  const resolveConfirmation = useCallback(
    async (action: "confirm" | "cancel") => {
      const pending = pendingConfirmation;
      const liveSess = sessionRef.current;
      const cmdSess = commandSessionRef.current;
      const sessionId = liveSess?.session_id ?? cmdSess?.sessionId;
      const sessionToken = liveSess?.session_access_token ?? cmdSess?.sessionToken;
      if (!pending || !sessionId || !sessionToken) return;
      setPendingConfirmation(null);
      setState("executing_task");

      try {
        const res = await confirmChitraguptAction(sessionToken, {
          session_id: sessionId,
          audit_id: pending.auditId,
          confirmation_token: pending.confirmationToken,
          action,
          trip_id: liveSess?.trip_id ?? activeTripId,
        });
        setToolActivity((prev) => [
          {
            id: makeId("conf"),
            toolName: pending.toolName,
            status: res.status,
            summary: action === "confirm" ? `${pending.toolName} confirmed` : `${pending.toolName} cancelled`,
            timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
          },
          ...prev.slice(0, 14),
        ]);
        applyUIAction(res.ui_action);
        appendTranscript(
          "assistant",
          action === "confirm"
            ? `Confirmed ${pending.toolName.replace(/_/g, " ")}. Status: ${res.status}.`
            : `Cancelled ${pending.toolName.replace(/_/g, " ")} safely.`,
          "text",
          true
        );
        const conn = connectionRef.current;
        if (conn) {
          await conn.send({
            event_type: "function_result",
            call_id: pending.toolCallId,
            name: pending.toolName,
            is_error: action === "cancel" || res.status === "failed",
            result: res.result,
          });
        }
        setState(conn ? "listening" : "disconnected");
      } catch (err) {
        setErrorMessage(err instanceof Error ? err.message : "Confirmation failed.");
        setState("error");
      }
    },
    [activeTripId, appendTranscript, applyUIAction, pendingConfirmation]
  );

  // Push debounced PII-redacted live screen snapshots into active Gemini Live 1 session
  useEffect(() => {
    const conn = connectionRef.current;
    if (!conn) return;
    const clean = sanitizeScreenState({
      ...screenState,
      updated_at: undefined,
    } as Record<string, unknown>);
    const serialized = JSON.stringify(clean);
    if (serialized === lastPushedScreenJsonRef.current) return;
    if (screenPushTimerRef.current != null) {
      window.clearTimeout(screenPushTimerRef.current);
    }
    screenPushTimerRef.current = window.setTimeout(() => {
      screenPushTimerRef.current = null;
      const activeConn = connectionRef.current;
      if (!activeConn) return;
      lastPushedScreenJsonRef.current = serialized;
      void activeConn
        .send(`[LIVE_SCREEN_CONTEXT] ${serialized}`)
        .catch(() => undefined);
    }, 350);
  }, [screenState]);

  // Clean up on full app unmount only (NOT on route navigation!)
  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      if (discoverLaunchTimerRef.current != null) window.clearTimeout(discoverLaunchTimerRef.current);
      if (screenPushTimerRef.current != null) window.clearTimeout(screenPushTimerRef.current);
      void stopVoiceSession();
      if (remoteAudioRef.current) {
        remoteAudioRef.current.remove();
        remoteAudioRef.current = null;
      }
    };
  }, [stopVoiceSession]);

  return (
    <ChitraguptContext.Provider
      value={{
        state,
        isExpanded,
        setIsExpanded,
        audioLevel,
        isMuted,
        toggleMute,
        liveSupported,
        errorMessage,
        degradedReason,
        session,
        transcripts,
        liveAssistantBuffer,
        toolActivity,
        pendingConfirmation,
        planDraft,
        discoverCitySelection,
        autoFillPlacesNonce,
        downloadPlanNonce,
        activeDayCommand,
        activePlaceCommand,
        olaRideCommand,
        brainProvider,
        lastEmotion,
        thinkingInfo,
        recalledMemoriesCount,
        lastEngine,
        activeTripId,
        screenState,
        reportScreenState,
        lastUIControlEvent,
        startVoiceSession,
        stopVoiceSession,
        interruptAssistant,
        sendText,
        resolveConfirmation,
        clearError: () => {
          setErrorMessage(null);
          setState(connectionRef.current ? "listening" : "disconnected");
        },
      }}
    >
      {children}
    </ChitraguptContext.Provider>
  );
}

export function useChitragupt() {
  const ctx = useContext(ChitraguptContext);
  if (!ctx) throw new Error("useChitragupt must be used inside ChitraguptProvider");
  return ctx;
}
