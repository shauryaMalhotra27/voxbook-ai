"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import AdminShell from "@/components/AdminShell";
import { voxFetch } from "@/lib/api";

export default function AdminOverviewPage() {
  const [stats, setStats] = useState<any>(null);
  const [appts, setAppts] = useState<any[]>([]);

  useEffect(() => {
    Promise.all([voxFetch<any>("/analytics/overview"), voxFetch<any[]>("/appointments")]).then(
      ([s, a]) => {
        setStats(s);
        setAppts(a.slice(0, 6));
      },
    );
  }, []);

  return (
    <AdminShell>
      <div className="mx-auto max-w-6xl space-y-6 p-6 lg:p-8">
        <header>
          <h1 className="text-2xl font-semibold">Clinical Voice Operations Overview</h1>
          <p className="mt-1 text-sm text-slate-500">
            Real-time containment, AI-booked appointments, and open receptionist handoffs.
          </p>
        </header>

        {stats && (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-2xl border border-slate-200 bg-white p-5">
              <p className="text-xs text-slate-500">Total Voice/Chat Calls</p>
              <p className="font-mono-metrics mt-2 text-2xl font-semibold">{stats.total_calls}</p>
            </div>
            <div className="rounded-2xl border border-slate-200 bg-white p-5">
              <p className="text-xs text-slate-500">AI Booked Appointments</p>
              <p className="font-mono-metrics mt-2 text-2xl font-semibold">
                {stats.ai_booked_appointments}
              </p>
            </div>
            <div className="rounded-2xl border border-slate-200 bg-white p-5">
              <p className="text-xs text-slate-500">Open Human Handoffs</p>
              <p className="font-mono-metrics mt-2 text-2xl font-semibold text-amber-700">
                {stats.open_handoffs}
              </p>
            </div>
            <div className="rounded-2xl border border-slate-200 bg-white p-5">
              <p className="text-xs text-slate-500">Containment Rate</p>
              <p className="font-mono-metrics mt-2 text-2xl font-semibold text-[#0F766E]">
                {stats.containment_rate_pct}%
              </p>
            </div>
          </div>
        )}

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-900">Upcoming Schedule</h2>
            <Link href="/admin/appointments" className="text-xs font-semibold text-[#0F766E]">
              Manage All &rarr;
            </Link>
          </div>
          <div className="mt-4 divide-y divide-slate-100 text-xs">
            {appts.map((a) => (
              <div key={a.id} className="flex items-center justify-between py-3">
                <div>
                  <span className="font-mono-metrics font-semibold text-[#0F766E]">
                    {a.confirmation_code}
                  </span>{" "}
                  <span className="font-medium text-slate-900">{a.customer_name}</span>
                  <p className="text-[11px] text-slate-500">
                    {a.service_name} &bull; {a.provider_name}
                  </p>
                </div>
                <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-[10px] font-semibold text-emerald-700">
                  {a.status}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </AdminShell>
  );
}
