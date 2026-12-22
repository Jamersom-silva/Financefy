import { createContext, useCallback, useContext, useEffect, useState } from "react";
import type { ReactNode } from "react";
import { API_BASE_URL, errorMessage, getApiSession, logoutSession, refreshSession, setApiSession } from "../api/api";

type User = { id: number; username: string; email: string };
export type AuthContextType = {
  user: User | null;
  accessToken: string | null;
  loading: boolean;
  login: (username: string, password: string) => Promise<void>;
  register: (username: string, email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshAccessToken: () => Promise<void>;
  updateUser: (user: User) => void;
};
const AuthContext = createContext<AuthContextType | undefined>(undefined);
async function authenticate(path: string, body: Record<string, string>) {
  const res = await fetch(`${API_BASE_URL}/auth/${path}/`, { method: "POST", credentials: "include", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!res.ok) throw new Error(await errorMessage(res));
  const data = await res.json();
  if (!data.access || !data.user) throw new Error("Resposta inválida do servidor.");
  setApiSession(data);
}
export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState(getApiSession);
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    const sync = () => setSession(getApiSession());
    window.addEventListener("financefy-session", sync);
    // Remove tokens stored by previous versions; access tokens now live in memory.
    localStorage.removeItem("token"); localStorage.removeItem("user");
    let active = true;
    refreshSession().catch(() => {}).finally(() => { if (active) setLoading(false); });
    return () => { active = false; window.removeEventListener("financefy-session", sync); };
  }, []);
  const login = useCallback((username: string, password: string) => authenticate("login", { username, password }), []);
  const register = useCallback((username: string, email: string, password: string) => authenticate("register", { username, email, password }), []);
  const logout = useCallback(logoutSession, []);
  const refreshAccessToken = useCallback(async () => { await refreshSession(); }, []);
  const updateUser = useCallback((user: User) => { const current = getApiSession(); if (current) setApiSession({ ...current, user }); }, []);
  return <AuthContext.Provider value={{ user: session?.user ?? null, accessToken: session?.access ?? null, loading, login, register, logout, refreshAccessToken, updateUser }}>{children}</AuthContext.Provider>;
}
export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside AuthProvider");
  return context;
}
