"use client";

import React, { useEffect, useState } from "react";
import AdminShell from "@/components/AdminShell";
import { getApiBase, voxFetch } from "@/lib/api";

export default function AdminAppointmentsPage() {
  const [appts, setAppts] = useState<any[]>([]);
  const load = () => voxFetch<any[]>("/appointments").then(setAppts);
  useEffect(() => {
    load();
  }, []);

  const cancelAppt = async (id: string) => {
    await voxFetch(`/appointments/${id}/cancel`, { method: "POST" });
    await load();
  };

  return (
    <AdminShell>
      <div className="mx-auto max-w-6xl space-y-6 p-6 lg:p-8">
        <header>
          <h1 className="text-2xl font-semibold">Appointment Schedule</h1>
          <p className="mt-1 text-sm text-slate-500">
            Verified calendar reservations with RFC 5545 `.ics` export and cancellation actions.
          </p>
        </header>

        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 text-[11px] font-semibold uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Code</th>
                <th className="px-4 py-3">Patient / Client</th>
                <th className="px-4 py-3">Service &amp; Provider</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {appts.map((a) => (
                <tr key={a.id}>
                  <td className="font-mono-metrics px-4 py-3 font-semibold text-[#0F766E]">
                    {a.confirmation_code}
                  </td>
                  <td className="px-4 py-3">
                    <p className="font-medium text-slate-900">{a.customer_name}</p>
                    <p className="font-mono-metrics text-[11px] text-slate-500">{a.customer_phone}</p>
                  </td>
                  <td className="px-4 py-3">
                    <p className="text-slate-900">{a.service_name}</p>
                    <p className="text-[11px] text-slate-500">{a.provider_name}</p>
                  </td>
                  <td className="px-4 py-3">
                    <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[10px] font-semibold">
                      {a.status}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-right space-x-2">
                    <a
                      href={`${getApiBase()}${a.ics_url}`}
                      className="text-[11px] font-semibold text-[#0F766E] underline"
                    >
                      .ics
                    </a>
                    {a.status === "CONFIRMED" && (
                      <button
                        type="button"
                        onClick={() => cancelAppt(a.id)}
                        className="rounded border border-rose-200 px-2 py-1 text-[11px] text-rose-700 hover:bg-rose-50"
                      >
                        Cancel
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </AdminShell>
  );
}
