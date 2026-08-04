"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import { useRouter } from "next/navigation";
import { api, logout } from "@/lib/api";
import type { User } from "@/lib/types";

interface AuthState {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string) => Promise<void>;
  signOut: () => void;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const router = useRouter();

  useEffect(() => {
    if (typeof window === "undefined") return;
    const token = window.localStorage.getItem("ji_access");
    if (!token) {
      setLoading(false);
      return;
    }
    api
      .me()
      .then((me) => setUser(me))
      .catch(() => {
        logout();
        router.replace("/login");
      })
      .finally(() => setLoading(false));
  }, [router]);

  const login = useCallback(
    async (email: string, password: string) => {
      const data = await api.login(email, password);
      setUser(data.user);
      router.push("/");
    },
    [router],
  );

  const register = useCallback(
    async (email: string, password: string) => {
      const data = await api.register(email, password);
      setUser(data.user);
      router.push("/");
    },
    [router],
  );

  const signOut = useCallback(() => {
    logout();
    setUser(null);
    router.replace("/login");
  }, [router]);

  return (
    <AuthContext.Provider value={{ user, loading, login, register, signOut }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
