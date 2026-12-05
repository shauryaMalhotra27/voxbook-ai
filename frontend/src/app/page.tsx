"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, AudioLines, CalendarCheck2, PhoneForwarded, ShieldCheck } from "lucide-react";
import { getApiBase } from "@/lib/api";

interface BizCard {
  id: string;
  name: string;
  slug: string;
  vertical: string;
  timezone: string;
  greeting_text: string;
}

export default function HomePage() {
  const [businesses, setBusinesses] = useState<BizCard[]>([]);

  useEffect(() => {
    fetch(`${getApiBase()}/api/v1/businesses`)
      .then((r) => (r.ok ? r.json() : []))
      .then(setBusinesses)
      .catch(() => {});
  }, []);

  return (
    <div className="min-h-screen bg-[#F8FAFC]">
      <header className="border-b border-slate-200 bg-white px-6 py-4">
        <div className="mx-auto flex max-w-6xl items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-full bg-[#0F766E] text-white">
              <AudioLines className="h-5 w-5" />
            </div>
            <span className="text-base font-bold tracking-tight text-slate-900">VoxBook AI</span>
          </div>
          <div className="flex items-center gap-3">
            <Link
              href="/login"
              className="rounded-lg border border-slate-200 px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              Operator Admin Login
            </Link>
            <Link
              href="/assistant"
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#0F766E] px-4 py-2 text-xs font-semibold text-white hover:bg-teal-700"
            >
              Launch Live Voice Studio
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </div>
      </header>

      <section className="mx-auto max-w-6xl px-6 py-14">
        <div className="max-w-3xl">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-teal-50 px-3 py-1 text-xs font-semibold text-[#0F766E] ring-1 ring-teal-200">
            <AudioLines className="h-3.5 w-3.5" />
            Duplex WebSocket Voice &amp; Zero-Double-Booking Engine
          </span>
          <h1 className="mt-4 text-4xl font-bold tracking-tight text-slate-900 sm:text-5xl">
            Clinical-precision voice AI that books verified calendar appointments in real time.
          </h1>
          <p className="mt-4 text-base leading-relaxed text-slate-600">
            Backed by atomic PostgreSQL/SQLite slot locking, RFC 5545 `.ics` invites, instant speech barge-in handling, and live human receptionist handoff over WebSocket.
          </p>
        </div>

        <div className="mt-10 grid gap-5 md:grid-cols-3">
          <div className="rounded-2xl border border-slate-200 bg-white p-6">
            <CalendarCheck2 className="h-6 w-6 text-[#0F766E]" />
            <h2 className="mt-3 text-base font-semibold">Deterministic Slot Engine</h2>
            <p className="mt-1 text-xs leading-relaxed text-slate-600">
              Open availability queries real provider schedules, lunch breaks, blackout dates, and buffer durations before offering times.
            </p>
          </div>
          <div className="rounded-2xl border border-slate-200 bg-white p-6">
            <PhoneForwarded className="h-6 w-6 text-amber-600" />
            <h2 className="mt-3 text-base font-semibold">Emergency Handoff Desk</h2>
            <p className="mt-1 text-xs leading-relaxed text-slate-600">
              Urgent symptom mentions or explicit operator requests escalate live into `/admin/handoffs` with full conversation context.
            </p>
          </div>
          <div className="rounded-2xl border border-slate-200 bg-white p-6">
            <ShieldCheck className="h-6 w-6 text-emerald-600" />
            <h2 className="mt-3 text-base font-semibold">Prompt Governance &amp; .ics</h2>
            <p className="mt-1 text-xs leading-relaxed text-slate-600">
              Versioned Gemini Live instructions paired with instant confirmation codes (`VB-XXXXX`) and downloadable calendar invites.
            </p>
          </div>
        </div>

        <h2 className="mt-12 text-lg font-semibold text-slate-900">Select a Live Demo Business</h2>
        <div className="mt-4 grid gap-4 md:grid-cols-3">
          {businesses.map((b) => (
            <Link
              key={b.id}
              href={`/assistant?business=${b.slug}`}
              className="group rounded-2xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-[#0F766E]"
            >
              <span className="rounded bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-700">
                {b.vertical}
              </span>
              <h3 className="mt-2.5 text-base font-semibold text-slate-900 group-hover:text-[#0F766E]">
                {b.name}
              </h3>
              <p className="mt-1 line-clamp-2 text-xs text-slate-600">{b.greeting_text}</p>
              <p className="mt-3 inline-flex items-center gap-1 text-xs font-semibold text-[#0F766E]">
                Start Booking Call &rarr;
              </p>
            </Link>
          ))}
        </div>
      </section>
    </div>
  );
}
