"use client";

import React, { useEffect, useState } from "react";
import AdminShell from "@/components/AdminShell";
import { voxFetch } from "@/lib/api";

export default function AdminCallsPage() {
  const [sessions, setSessions] = useState<any[]>([]);
  useEffect(() => {
    voxFetch<any[]>("/sessions").then(setSessions);
  }, []);

  return (
    <AdminShell>
      <div className="mx-auto max-w-6xl space-y-6 p-6 lg:p-8">
        <header>
          <h1 className="text-2xl font-semibold">Call &amp; Transcript Audit</h1>
          <p className="mt-1 text-sm text-slate-500">
            Complete turn-by-turn transcripts with SlotEngine tool trace attribution.
          </p>
        </header>

        <div className="space-y-4">
          {sessions.map((s) => (
            <div key={s.id} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3 text-xs">
                <div className="flex items-center gap-2">
                  <span className="rounded bg-teal-50 px-2 py-0.5 text-[10px] font-semibold text-[#0F766E]">
                    {s.channel}
                  </span>
                  <span className="font-semibold text-slate-900">{s.status}</span>
                </div>
                <span className="font-mono-metrics text-[11px] text-slate-500">
                  {s.turn_count} turns &bull; ${s.total_cost_usd}
                </span>
              </div>
              <div className="mt-3 space-y-2 text-xs">
                {s.turns?.map((t: any) => (
                  <div key={t.id} className="rounded-lg bg-slate-50 p-2.5">
                    <span className="font-mono-metrics font-semibold text-[#0F766E]">
                      {t.speaker}
                    </span>
                    {t.tool_name && (
                      <span className="font-mono-metrics ml-2 rounded bg-indigo-50 px-1.5 py-0.5 text-[10px] text-indigo-700">
                        tool: {t.tool_name}
                      </span>
                    )}
                    <p className="mt-1 text-slate-800">{t.text}</p>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>
    </AdminShell>
  );
}
