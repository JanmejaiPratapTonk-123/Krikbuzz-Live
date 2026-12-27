import { create } from "zustand";
import type { User } from "../types/match";

const STORAGE_KEY = "krikbuzz_auth_v1";

interface AuthState {
  token: string | null;
  user: User | null;
  setAuth: (token: string, user: User) => void;
  logout: () => void;
}

function loadStoredAuth(): { token: string | null; user: User | null } {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return { token: null, user: null };
    const parsed = JSON.parse(raw);
    if (parsed?.token && parsed?.user) {
      return { token: parsed.token, user: parsed.user };
    }
  } catch {
    // ignore storage errors
  }
  return { token: null, user: null };
}

const initial = loadStoredAuth();

export const useAuthStore = create<AuthState>((set) => ({
  token: initial.token,
  user: initial.user,
  setAuth: (token, user) => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({ token, user }));
    } catch {
      // ignore
    }
    set({ token, user });
  },
  logout: () => {
    try {
      localStorage.removeItem(STORAGE_KEY);
    } catch {
      // ignore
    }
    set({ token: null, user: null });
  },
}));
