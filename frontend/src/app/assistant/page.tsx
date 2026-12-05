"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  AudioLines,
  CalendarCheck2,
  Download,
  Mic,
  MicOff,
  PhoneForwarded,
  Send,
  Volume2,
  VolumeX,
} from "lucide-react";
import { getApiBase, getWsBase } from "@/lib/api";

interface TurnItem {
  id: string;
  speaker: "USER" | "ASSISTANT" | "HUMAN_AGENT";
  text: string;
  tool_events?: Array<{ tool: string; slots_found?: number; confirmation_code?: string }>;
  suggested_slots?: Array<{
    slot_token: string;
    provider_name: string;
    service_name: string;
    local_label: string;
  }>;
  confirmation_card?: {
    appointment_id: string;
    confirmation_code: string;
    service_name: string;
    provider_name: string;
    start_at: string;
    ics_url: string;
  } | null;
  latency_ms?: number;
}

export default function VoiceAssistantPage() {
  const [businesses, setBusinesses] = useState<Array<{ slug: string; name: string }>>([]);
  const [businessSlug, setBusinessSlug] = useState("harborview-dental");
  const [sessionId, setSessionId] = useState("");
  const [wsConnected, setWsConnected] = useState(false);
  const [orbState, setOrbState] = useState<"idle" | "listening" | "thinking" | "speaking" | "handoff">("idle");
  const [turns, setTurns] = useState<TurnItem[]>([]);
  const [inputText, setInputText] = useState("");
  const [voiceTtsEnabled, setVoiceTtsEnabled] = useState(false);
  const [telemetry, setTelemetry] = useState<Record<string, any>>({});
  const [toolBanner, setToolBanner] = useState("");
  const wsRef = useRef<WebSocket | null>(null);

  const speakText = useCallback(
    (txt: string) => {
      if (!voiceTtsEnabled || typeof window === "undefined" || !("speechSynthesis" in window)) return;
      window.speechSynthesis.cancel();
      const utt = new SpeechSynthesisUtterance(txt);
      utt.rate = 1.05;
      window.speechSynthesis.speak(utt);
    },
    [voiceTtsEnabled],
  );

  const initSession = useCallback(
    async (slug: string) => {
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }
      setTurns([]);
      setTelemetry({});
      setToolBanner("");
      setOrbState("idle");

      const res = await fetch(`${getApiBase()}/api/v1/auth/ws-ticket`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ business_slug: slug, channel: "VOICE_WS" }),
      });
      if (!res.ok) return;
      const ticketData = await res.json();
      setSessionId(ticketData.session_id);
      setTurns([
        {
          id: "greeting",
          speaker: "ASSISTANT",
          text: ticketData.greeting_text,
        },
      ]);

      const wsUrl = `${getWsBase()}${ticketData.ws_url}`;
      const sock = new WebSocket(wsUrl);
      wsRef.current = sock;

      sock.onopen = () => setWsConnected(true);
      sock.onclose = () => setWsConnected(false);
      sock.onmessage = (evt) => {
        const msg = JSON.parse(evt.data);
        if (msg.type === "tool_status") {
          setToolBanner(msg.summary);
          setOrbState("thinking");
        } else if (msg.type === "interrupted") {
          if (typeof window !== "undefined" && "speechSynthesis" in window) {
            window.speechSynthesis.cancel();
          }
          setOrbState("listening");
        } else if (msg.type === "human_agent_message") {
          setOrbState("handoff");
          setTurns((prev) => [
            ...prev,
            {
              id: `ha-${Date.now()}`,
              speaker: "HUMAN_AGENT",
              text: `${msg.agent_name}: ${msg.text}`,
            },
          ]);
        } else if (msg.type === "assistant_turn") {
          setToolBanner("");
          setOrbState(msg.handoff_ticket ? "handoff" : "speaking");
          setTelemetry(msg.context || {});
          setTurns((prev) => [
            ...prev,
            {
              id: `a-${Date.now()}`,
              speaker: "ASSISTANT",
              text: msg.text,
              tool_events: msg.tool_events,
              suggested_slots: msg.suggested_slots,
              confirmation_card: msg.confirmation_card,
              latency_ms: msg.latency_ms,
            },
          ]);
          speakText(msg.text);
        }
      };
    },
    [speakText],
  );

  useEffect(() => {
    fetch(`${getApiBase()}/api/v1/businesses`)
      .then((r) => r.json())
      .then((list) => setBusinesses(list))
      .catch(() => {});
  }, []);

  useEffect(() => {
    initSession(businessSlug);
    return () => {
      wsRef.current?.close();
    };
  }, [businessSlug, initSession]);

  const sendMessage = async (text: string, slotToken?: string) => {
    if (!text.trim() || !sessionId) return;
    setTurns((prev) => [...prev, { id: `u-${Date.now()}`, speaker: "USER", text }]);
    setInputText("");
    setOrbState("thinking");

    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(
        JSON.stringify({
          type: slotToken ? "select_slot" : "user_text",
          text,
          slot_token: slotToken,
        }),
      );
      return;
    }

    const res = await fetch(`${getApiBase()}/api/v1/sessions/${sessionId}/turns`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, slot_token: slotToken }),
    });
    const data = await res.json();
    setTelemetry(data.context || {});
    setOrbState(data.handoff_ticket ? "handoff" : "idle");
    setTurns((prev) => [
      ...prev,
      {
        id: `a-${Date.now()}`,
        speaker: "ASSISTANT",
        text: data.text,
        tool_events: data.tool_events,
        suggested_slots: data.suggested_slots,
        confirmation_card: data.confirmation_card,
        latency_ms: data.latency_ms,
      },
    ]);
  };

  const triggerMicInput = () => {
    const SpeechRec =
      (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRec) {
      sendMessage("Book a teeth cleaning tomorrow afternoon please.");
      return;
    }
    setOrbState("listening");
    const rec = new SpeechRec();
    rec.lang = "en-US";
    rec.onresult = (evt: any) => {
      const spoken = evt.results?.[0]?.[0]?.transcript || "";
      if (spoken) sendMessage(spoken);
    };
    rec.onerror = () => setOrbState("idle");
    rec.start();
  };

  return (
    <div className="flex min-h-screen flex-col bg-[#F8FAFC]">
      {/* Studio Top Bar */}
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-[#0B1120] px-6 py-3.5 text-white">
        <div className="flex items-center gap-3">
          <Link href="/" className="flex items-center gap-2 font-semibold text-white">
            <AudioLines className="h-5 w-5 text-teal-400" />
            VoxBook Studio
          </Link>
          <select
            aria-label="Select business"
            value={businessSlug}
            onChange={(e) => setBusinessSlug(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-slate-100"
          >
            {businesses.map((b) => (
              <option key={b.slug} value={b.slug}>
                {b.name}
              </option>
            ))}
          </select>
        </div>

        <div className="flex items-center gap-3 text-xs">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-slate-900 px-3 py-1">
            <span
              className={`h-2 w-2 rounded-full ${wsConnected ? "bg-emerald-400" : "bg-amber-400"}`}
            />
            {wsConnected ? "WebSocket Duplex Connected" : "Connecting..."}
          </span>
          <button
            type="button"
            onClick={() => setVoiceTtsEnabled(!voiceTtsEnabled)}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-700 px-2.5 py-1.5 hover:bg-slate-800"
          >
            {voiceTtsEnabled ? <Volume2 className="h-3.5 w-3.5 text-teal-400" /> : <VolumeX className="h-3.5 w-3.5" />}
            TTS {voiceTtsEnabled ? "On" : "Off"}
          </button>
          <Link href="/admin" className="rounded-lg bg-slate-800 px-3 py-1.5 hover:bg-slate-700">
            Admin Console &rarr;
          </Link>
        </div>
      </header>

      {/* Main 3-Pane Voice Console */}
      <div className="mx-auto grid w-full max-w-7xl flex-1 gap-6 p-6 lg:grid-cols-4">
        {/* Left Acoustic Voice Orb Stage */}
        <section className="flex flex-col items-center justify-between rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="text-center">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Voice Stage
            </p>
            <p className="font-mono-metrics mt-1 text-xs text-[#0F766E]">
              State: {orbState.toUpperCase()}
            </p>
          </div>

          <div
            className={`my-8 flex h-36 w-36 items-center justify-center rounded-full border-4 transition-all ${
              orbState === "thinking"
                ? "animate-pulse border-teal-400 bg-teal-50"
                : orbState === "handoff"
                  ? "border-amber-500 bg-amber-50"
                  : "border-[#0F766E]/40 bg-teal-50/70"
            }`}
          >
            <div className="flex h-24 w-24 items-center justify-center rounded-full bg-[#0F766E] text-white shadow-lg">
              <AudioLines className="h-10 w-10" />
            </div>
          </div>

          <div className="w-full space-y-2">
            <button
              type="button"
              onClick={triggerMicInput}
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-[#0F766E] px-4 py-2.5 text-xs font-semibold text-white hover:bg-teal-700"
            >
              <Mic className="h-4 w-4" />
              Speak / Simulate Voice
            </button>
            <button
              type="button"
              onClick={() => wsRef.current?.send(JSON.stringify({ type: "interrupt" }))}
              className="flex w-full items-center justify-center gap-2 rounded-xl border border-slate-200 px-4 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <MicOff className="h-3.5 w-3.5" />
              Barge-In Interrupt
            </button>
            <button
              type="button"
              onClick={() => sendMessage("Please connect me to a human receptionist.")}
              className="flex w-full items-center justify-center gap-2 rounded-xl border border-amber-200 bg-amber-50 px-4 py-2 text-xs font-medium text-amber-800 hover:bg-amber-100"
            >
              <PhoneForwarded className="h-3.5 w-3.5" />
              Speak to Human
            </button>
          </div>
        </section>

        {/* Center Live Transcript & Booking Slot Chips */}
        <section className="flex flex-col rounded-2xl border border-slate-200 bg-white shadow-sm lg:col-span-2">
          <div className="border-b border-slate-200 px-5 py-3">
            <h1 className="text-sm font-semibold text-slate-900">Conversational Booking Transcript</h1>
            <p className="text-xs text-slate-500">
              Try: &ldquo;Book a teeth cleaning tomorrow afternoon for Hannah Brooks, phone +15550192834&rdquo;
            </p>
          </div>

          <div className="flex-1 space-y-4 overflow-y-auto p-5" aria-live="polite">
            {turns.map((t) => (
              <div
                key={t.id}
                className={t.speaker === "USER" ? "flex justify-end" : ""}
              >
                <div
                  className={`max-w-[90%] rounded-2xl p-4 text-xs leading-relaxed ${
                    t.speaker === "USER"
                      ? "bg-[#0B1120] text-white"
                      : t.speaker === "HUMAN_AGENT"
                        ? "border border-amber-200 bg-amber-50 text-amber-950"
                        : "border border-slate-200 bg-slate-50 text-slate-800"
                  }`}
                >
                  <p className="mb-1 text-[10px] font-semibold uppercase opacity-70">{t.speaker}</p>
                  <p className="text-[13px]">{t.text}</p>

                  {t.suggested_slots && t.suggested_slots.length > 0 && (
                    <div className="mt-3 flex flex-wrap gap-2">
                      {t.suggested_slots.map((sl) => (
                        <button
                          key={sl.slot_token}
                          type="button"
                          onClick={() =>
                            sendMessage(
                              `Reserve ${sl.local_label} with ${sl.provider_name}`,
                              sl.slot_token,
                            )
                          }
                          className="rounded-lg border border-teal-300 bg-white px-2.5 py-1.5 text-[11px] font-semibold text-[#0F766E] hover:bg-teal-50"
                        >
                          {sl.local_label} &bull; {sl.provider_name}
                        </button>
                      ))}
                    </div>
                  )}

                  {t.confirmation_card && (
                    <div className="mt-3 rounded-xl border border-emerald-200 bg-emerald-50 p-3.5 text-emerald-950">
                      <div className="flex items-center justify-between">
                        <span className="inline-flex items-center gap-1.5 font-semibold text-emerald-800">
                          <CalendarCheck2 className="h-4 w-4" />
                          Confirmed Booking
                        </span>
                        <span className="font-mono-metrics rounded bg-emerald-700 px-2 py-0.5 text-[11px] font-semibold text-white">
                          {t.confirmation_card.confirmation_code}
                        </span>
                      </div>
                      <p className="mt-1.5 text-xs">
                        {t.confirmation_card.service_name} with {t.confirmation_card.provider_name}
                      </p>
                      <a
                        href={`${getApiBase()}${t.confirmation_card.ics_url}`}
                        target="_blank"
                        rel="noreferrer"
                        className="mt-2 inline-flex items-center gap-1 text-[11px] font-semibold text-emerald-800 underline"
                      >
                        <Download className="h-3.5 w-3.5" />
                        Download .ics Calendar Invite
                      </a>
                    </div>
                  )}
                </div>
              </div>
            ))}
            {toolBanner && (
              <p className="font-mono-metrics text-xs text-teal-700">{toolBanner}</p>
            )}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              sendMessage(inputText);
            }}
            className="flex gap-2 border-t border-slate-200 p-3.5"
          >
            <input
              type="text"
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              placeholder="Type your booking request, name & phone..."
              className="flex-1 rounded-xl border border-slate-300 px-3.5 py-2 text-xs outline-none focus:border-[#0F766E]"
            />
            <button
              type="submit"
              disabled={!inputText.trim()}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#0F766E] px-4 py-2 text-xs font-semibold text-white hover:bg-teal-700 disabled:opacity-50"
            >
              <Send className="h-3.5 w-3.5" />
              Send
            </button>
          </form>
        </section>

        {/* Right AI Telemetry Drawer */}
        <aside className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            Slot &amp; NLU Telemetry
          </h2>
          <p className="mt-1 text-[11px] text-slate-500">
            Prompt: <span className="font-mono-metrics text-slate-800">v1.1-clinic-empathetic</span>
          </p>
          <pre className="font-mono-metrics mt-4 overflow-auto rounded-xl bg-slate-900 p-3 text-[11px] text-teal-300">
            {JSON.stringify(telemetry, null, 2)}
          </pre>
        </aside>
      </div>
    </div>
  );
}
