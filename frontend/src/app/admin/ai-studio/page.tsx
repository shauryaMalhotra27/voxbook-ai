"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, Plus } from "lucide-react";
import AdminShell from "@/components/AdminShell";
import { voxFetch } from "@/lib/api";

export default function AiStudioPage() {
  const [prompts, setPrompts] = useState<any[]>([]);
  const [tag, setTag] = useState("");
  const [instruction, setInstruction] = useState("");

  const load = () => voxFetch<any[]>("/prompts").then(setPrompts);
  useEffect(() => {
    load();
  }, []);

  const createPrompt = async (e: React.FormEvent) => {
    e.preventDefault();
    await voxFetch("/prompts", {
      method: "POST",
      body: JSON.stringify({
        version_tag: tag,
        system_instruction: instruction,
      }),
    });
    setTag("");
    setInstruction("");
    await load();
  };

  const activate = async (id: string) => {
    await voxFetch(`/prompts/${id}/activate`, { method: "POST" });
    await load();
  };

  return (
    <AdminShell>
      <div className="mx-auto max-w-5xl space-y-6 p-6 lg:p-8">
        <header>
          <h1 className="text-2xl font-semibold">Prompt Versioning &amp; AI Governance</h1>
          <p className="mt-1 text-sm text-slate-500">
            Version-controlled Gemini Live system instructions with atomic activation and rollback.
          </p>
        </header>

        <form onSubmit={createPrompt} className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5">
          <h2 className="text-sm font-semibold">Author New Prompt Revision</h2>
          <input
            type="text"
            required
            placeholder="Version tag (e.g. v1.2-dental-fast)"
            value={tag}
            onChange={(e) => setTag(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
          />
          <textarea
            rows={3}
            required
            placeholder="System instruction..."
            value={instruction}
            onChange={(e) => setInstruction(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
          />
          <button
            type="submit"
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#0F766E] px-4 py-2 text-xs font-semibold text-white"
          >
            <Plus className="h-3.5 w-3.5" />
            Save Version
          </button>
        </form>

        <div className="space-y-3">
          {prompts.map((p) => (
            <div key={p.id} className="rounded-2xl border border-slate-200 bg-white p-5">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span className="font-mono-metrics text-sm font-semibold text-slate-900">
                    {p.version_tag}
                  </span>
                  <span className="font-mono-metrics text-[11px] text-slate-500">{p.model_name}</span>
                </div>
                {p.is_active ? (
                  <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-[10px] font-semibold text-emerald-700">
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    ACTIVE
                  </span>
                ) : (
                  <button
                    type="button"
                    onClick={() => activate(p.id)}
                    className="rounded-lg border border-slate-200 px-3 py-1 text-xs font-medium hover:bg-slate-50"
                  >
                    Activate
                  </button>
                )}
              </div>
              <p className="mt-2 text-xs leading-relaxed text-slate-700">{p.system_instruction}</p>
            </div>
          ))}
        </div>
      </div>
    </AdminShell>
  );
}
