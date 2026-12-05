const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8005";
const WS_BASE = process.env.NEXT_PUBLIC_WS_URL || "ws://localhost:8005";

const TOKEN_KEY = "voxbook_access_token";
const USER_KEY = "voxbook_user";

export interface VoxUser {
  id: string;
  business_id: string | null;
  email: string;
  full_name: string;
  role: string;
}

export function getApiBase() {
  return API_BASE;
}

export function getWsBase() {
  return WS_BASE;
}

export function getVoxToken() {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TOKEN_KEY);
}

export function getVoxUser(): VoxUser | null {
  if (typeof window === "undefined") return null;
  const raw = window.localStorage.getItem(USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as VoxUser;
  } catch {
    return null;
  }
}

export function clearVoxAuth() {
  if (typeof window === "undefined") return;
  window.localStorage.removeItem(TOKEN_KEY);
  window.localStorage.removeItem(USER_KEY);
}

export async function voxLogin(email: string, password: string): Promise<VoxUser> {
  const res = await fetch(`${API_BASE}/api/v1/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err?.detail || "Invalid login credentials");
  }
  const data = await res.json();
  window.localStorage.setItem(TOKEN_KEY, data.access_token);
  window.localStorage.setItem(USER_KEY, JSON.stringify(data.user));
  return data.user as VoxUser;
}

export async function voxFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getVoxToken();
  const headers = new Headers(init.headers || {});
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (!headers.has("Content-Type")) headers.set("Content-Type", "application/json");

  const res = await fetch(`${API_BASE}/api/v1${path}`, { ...init, headers });
  if (res.status === 401 && typeof window !== "undefined") {
    clearVoxAuth();
    window.location.href = "/login";
    throw new Error("Unauthorized");
  }
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err?.detail || `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}
