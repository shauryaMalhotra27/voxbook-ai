"use client";

import React, { useEffect, useState } from "react";
import { PhoneForwarded, Send } from "lucide-react";
import AdminShell from "@/components/AdminShell";
import { voxFetch } from "@/lib/api";

export default function AdminHandoffsPage() {
  const [tickets, setTickets] = useState<any[]>([]);
  const [selected, setSelected] = useState<any>(null);
  const [replyText, setReplyText] = useState("");
  const [notice, setNotice] = useState("");

  const load = async () => {
    const list = await voxFetch<any[]>("/handoffs");
    setTickets(list);
    if (list[0]) setSelected(list[0]);
  };
  useEffect(() => {
    load();
  }, []);

  const claim = async (id: string) => {
    await voxFetch(`/handoffs/${id}/claim`, { method: "POST" });
    setNotice("Escalation claimed — live WebSocket reply active.");
    await load();
  };

  const sendReply = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected || !replyText.trim()) return;
    await voxFetch(`/handoffs/${selected.id}/reply`, {
      method: "POST",
      body: JSON.stringify({ text: replyText }),
    });
    setReplyText("");
    setNotice("Receptionist reply delivered into customer session.");
  };

  const resolve = async (id: string) => {
    await voxFetch(`/handoffs/${id}/resolve`, { method: "POST" });
    setNotice("Handoff ticket marked RESOLVED.");
    await load();
  };

  return (
    <AdminShell>
      <div className="mx-auto max-w-6xl space-y-6 p-6 lg:p-8">
        <header>
          <h1 className="text-2xl font-semibold">Live Receptionist Escalation Desk</h1>
          <p className="mt-1 text-sm text-slate-500">
            Urgent clinical triggers and caller escalation requests routed in real time.
          </p>
        </header>

        {notice && (
          <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-800">
            {notice}
          </div>
        )}

        <div className="grid gap-6 lg:grid-cols-3">
          <div className="space-y-3">
            {tickets.map((t) => (
              <div
                key={t.id}
                onClick={() => setSelected(t)}
                className={`cursor-pointer rounded-2xl border bg-white p-4 transition ${
                  selected?.id === t.id ? "border-[#0F766E] ring-1 ring-teal-200" : "border-slate-200"
                }`}
              >
                <div className="flex items-center justify-between text-xs">
                  <span
                    className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                      t.urgency === "EMERGENCY"
                        ? "bg-rose-50 text-rose-700"
                        : "bg-amber-50 text-amber-800"
                    }`}
                  >
                    {t.urgency}
                  </span>
                  <span className="font-mono-metrics text-[11px] text-slate-500">{t.status}</span>
                </div>
                <p className="mt-2 text-xs font-medium text-slate-900">{t.reason}</p>
              </div>
            ))}
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5 lg:col-span-2">
            {selected ? (
              <div className="space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2 text-sm font-semibold">
                    <PhoneForwarded className="h-4 w-4 text-amber-600" />
                    Escalation Context Snapshot
                  </div>
                  <div className="flex gap-2">
                    {selected.status === "OPEN" && (
                      <button
                        type="button"
                        onClick={() => claim(selected.id)}
                        className="rounded-lg bg-[#0F766E] px-3 py-1.5 text-xs font-semibold text-white"
                      >
                        Claim Call
                      </button>
                    )}
                    {selected.status !== "RESOLVED" && (
                      <button
                        type="button"
                        onClick={() => resolve(selected.id)}
                        className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium"
                      >
                        Resolve Escalation
                      </button>
                    )}
                  </div>
                </div>

                <pre className="font-mono-metrics rounded-xl bg-slate-900 p-4 text-xs text-teal-300">
                  {JSON.stringify(selected.context_snapshot, null, 2)}
                </pre>

                <form onSubmit={sendReply} className="flex gap-2 pt-2">
                  <input
                    type="text"
                    value={replyText}
                    onChange={(e) => setReplyText(e.target.value)}
                    placeholder="Type live operator message pushed straight to caller session..."
                    className="flex-1 rounded-xl border border-slate-300 px-3.5 py-2 text-xs"
                  />
                  <button
                    type="submit"
                    className="inline-flex items-center gap-1.5 rounded-xl bg-[#0F766E] px-4 py-2 text-xs font-semibold text-white"
                  >
                    <Send className="h-3.5 w-3.5" />
                    Push Reply
                  </button>
                </form>
              </div>
            ) : (
              <p className="text-xs text-slate-500">Select an escalation ticket to inspect context.</p>
            )}
          </div>
        </div>
      </div>
    </AdminShell>
  );
}
