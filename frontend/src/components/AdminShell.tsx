"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  AudioLines,
  Calendar,
  LayoutDashboard,
  LogOut,
  PhoneCall,
  PhoneForwarded,
  Sparkles,
} from "lucide-react";
import { clearVoxAuth, getVoxToken, getVoxUser, type VoxUser } from "@/lib/api";

const NAV = [
  { href: "/admin", label: "Overview", icon: LayoutDashboard },
  { href: "/admin/appointments", label: "Appointments", icon: Calendar },
  { href: "/admin/handoffs", label: "Human Handoffs", icon: PhoneForwarded },
  { href: "/admin/calls", label: "Call Transcripts", icon: PhoneCall },
  { href: "/admin/ai-studio", label: "Prompt & AI Studio", icon: Sparkles },
];

export default function AdminShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [user, setUser] = useState<VoxUser | null>(null);

  useEffect(() => {
    const u = getVoxUser();
    const t = getVoxToken();
    if (!u || !t) {
      router.replace("/login");
      return;
    }
    setUser(u);
  }, [router]);

  const logout = () => {
    clearVoxAuth();
    router.replace("/login");
  };

  if (!user) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F8FAFC] text-xs text-slate-500">
        Loading VoxBook Clinical Operations Console...
      </div>
    );
  }

  return (
    <div className="flex min-h-screen bg-[#F8FAFC] text-slate-900">
      <aside className="hidden w-60 shrink-0 flex-col bg-[#0B1120] text-slate-100 lg:flex">
        <div className="flex h-16 items-center gap-2.5 border-b border-slate-800 px-5">
          <div className="flex h-8 w-8 items-center justify-center rounded-full bg-[#0F766E] text-teal-100">
            <AudioLines className="h-4 w-4" />
          </div>
          <div>
            <p className="text-sm font-semibold text-white">VoxBook AI</p>
            <p className="text-[11px] text-slate-400">Harborview Dental Care</p>
          </div>
        </div>

        <nav className="flex-1 space-y-1 p-3" aria-label="VoxBook Admin">
          {NAV.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs font-medium transition ${
                  active
                    ? "bg-teal-600/20 text-teal-300 ring-1 ring-teal-500/40"
                    : "text-slate-300 hover:bg-slate-800 hover:text-white"
                }`}
              >
                <Icon className="h-4 w-4" />
                <span>{item.label}</span>
              </Link>
            );
          })}

          <div className="pt-3">
            <Link
              href="/assistant"
              className="flex items-center gap-2 rounded-lg bg-[#0F766E] px-3 py-2 text-xs font-semibold text-white hover:bg-teal-700"
            >
              <AudioLines className="h-4 w-4" />
              Open Live Voice Studio
            </Link>
          </div>
        </nav>

        <div className="border-t border-slate-800 p-4">
          <div className="flex items-center justify-between">
            <div className="min-w-0">
              <p className="truncate text-xs font-semibold text-white">{user.full_name}</p>
              <p className="truncate text-[10px] text-slate-400">{user.role}</p>
            </div>
            <button
              type="button"
              onClick={logout}
              title="Sign Out"
              className="rounded p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        </div>
      </aside>
      <main className="min-w-0 flex-1">{children}</main>
    </div>
  );
}
