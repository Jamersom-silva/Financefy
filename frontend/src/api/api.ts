import { toast } from "react-hot-toast";

export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || import.meta.env.VITE_API_URL || "/api/v1").replace(/\/+$/, "");

type SessionUser = { id: number; username: string; email: string };
type Session = { access: string; user: SessionUser };
let session: Session | null = null;
let refreshing: Promise<Session> | null = null;
let generation = 0;

export function setApiSession(value: Session | null) {
  generation += 1;
  session = value;
  window.dispatchEvent(new Event("financefy-session"));
}
export function getApiSession() { return session; }
export async function logoutSession() {
  setApiSession(null);
  if (refreshing) await refreshing.catch(() => {});
  try { await fetch(`${API_BASE_URL}/auth/logout/`, { method: "POST", credentials: "include" }); }
  finally { setApiSession(null); }
}

export async function refreshSession(): Promise<Session> {
  if (refreshing) return refreshing;
  const currentGeneration = generation;
  refreshing = (async () => {
    const res = await fetch(`${API_BASE_URL}/auth/refresh/`, { method: "POST", credentials: "include" });
    if (!res.ok) throw new Error("Sessão expirada.");
    const data: Session = await res.json();
    if (!data.access || !data.user) throw new Error("Resposta inválida do servidor.");
    if (currentGeneration !== generation) throw new Error("Sessão alterada.");
    setApiSession(data);
    return data;
  })().catch((err) => {
    if (currentGeneration === generation) setApiSession(null);
    throw err;
  }).finally(() => { refreshing = null; });
  return refreshing;
}

export async function errorMessage(res: Response) {
  const text = await res.text();
  try {
    const data = JSON.parse(text);
    if (data && typeof data === "object") {
      if (data.detail) return String(data.detail);
      return Object.entries(data).map(([key, value]) => `${key}: ${Array.isArray(value) ? value.join(", ") : String(value)}`).join(" | ");
    }
  } catch { /* non-JSON error */ }
  return `Erro ${res.status}: ${res.statusText || "falha na solicitação"}`;
}

async function request(endpoint: string, init: RequestInit = {}): Promise<Response> {
  const url = `${API_BASE_URL}${endpoint}`;
  const send = () => {
    const headers = new Headers(init.headers);
    if (session?.access) headers.set("Authorization", `Bearer ${session.access}`);
    return fetch(url, { ...init, headers, credentials: "include" });
  };
  const originalToken = session?.access;
  let res = await send();
  if (res.status === 401 && originalToken) {
    try {
      if (session?.access === originalToken) await refreshSession();
      if (session) res = await send();
    } catch { /* handle original 401 below */ }
  }
  if (!res.ok) {
    const message = await errorMessage(res);
    if (res.status === 401) setApiSession(null);
    toast.error(message);
    throw new Error(message);
  }
  return res;
}

export async function apiGet<T = unknown>(endpoint: string): Promise<T> {
  return (await (await request(endpoint)).json()) as T;
}
export async function apiRequest<T = unknown>(endpoint: string, method: "POST" | "PUT" | "DELETE" | "PATCH" = "POST", body?: Record<string, unknown> | FormData, isMultipart = false): Promise<T> {
  const res = await request(endpoint, { method, headers: isMultipart ? {} : { "Content-Type": "application/json" }, body: isMultipart ? body as FormData : body ? JSON.stringify(body) : undefined });
  return res.status === 204 ? {} as T : await res.json() as T;
}
export async function apiDownload(endpoint: string): Promise<Blob> {
  return (await request(endpoint)).blob();
}
export async function apiUpload<T = unknown>(endpoint: string, file: File, fieldName = "file"): Promise<T> {
  const data = new FormData(); data.append(fieldName, file);
  return apiRequest<T>(endpoint, "POST", data, true);
}
