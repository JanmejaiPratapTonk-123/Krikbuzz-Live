import { useAuthStore } from "../stores/useAuthStore";
import type {
  AskMatchResponse,
  AuthResponse,
  BallEvent,
  ChatMessage,
  LeaderboardResponse,
  MatchDetail,
  MyPredictionsResponse,
  PredictionBucket,
  PredictionItem,
} from "../types/match";

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");
const OFFLINE_SNAPSHOT_KEY = "krikbuzz_offline_match_snapshot_v1";

export class ApiError extends Error {
  status: number;
  code?: string;

  constructor(message: string, status: number, code?: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = useAuthStore.getState().token;
  const headers = new Headers(options.headers || {});
  if (!headers.has("Content-Type") && options.body) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    let code: string | undefined;
    try {
      const data = await res.json();
      if (typeof data?.error?.message === "string") {
        message = data.error.message;
        code = data.error.code;
      } else if (typeof data?.detail === "string") {
        message = data.detail;
      } else if (Array.isArray(data?.detail) && data.detail[0]?.msg) {
        message = data.detail[0].msg;
      }
    } catch {
      // ignore json parse failure
    }
    throw new ApiError(message, res.status, code);
  }

  return res.json() as Promise<T>;
}

export function saveOfflineSnapshot(match: MatchDetail): void {
  try {
    localStorage.setItem(
      OFFLINE_SNAPSHOT_KEY,
      JSON.stringify({ match, savedAt: new Date().toISOString() })
    );
  } catch {
    // ignore quota issues
  }
}

export function loadOfflineSnapshot(): { match: MatchDetail; savedAt: string } | null {
  try {
    const raw = localStorage.getItem(OFFLINE_SNAPSHOT_KEY);
    if (!raw) return null;
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

export const api = {
  signup: (email: string, password: string, name: string) =>
    request<AuthResponse>("/api/auth/signup", {
      method: "POST",
      body: JSON.stringify({ email, password, name }),
    }),

  login: (email: string, password: string) =>
    request<AuthResponse>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),

  getMatch: async (matchId: string): Promise<MatchDetail> => {
    const data = await request<MatchDetail>(`/api/matches/${matchId}`);
    saveOfflineSnapshot(data);
    return data;
  },

  getBallsSince: (matchId: string, since: number) =>
    request<{ balls: BallEvent[] }>(`/api/matches/${matchId}/balls?since=${since}`),

  submitPrediction: (
    matchId: string,
    innings: number,
    over: number,
    bucket: PredictionBucket
  ) =>
    request<PredictionItem>(`/api/matches/${matchId}/predictions`, {
      method: "POST",
      body: JSON.stringify({ innings, over, bucket }),
    }),

  getLeaderboard: (matchId: string) =>
    request<LeaderboardResponse>(`/api/matches/${matchId}/leaderboard`),

  getMyPredictions: (matchId: string) =>
    request<MyPredictionsResponse>(`/api/matches/${matchId}/predictions/me`),

  getChatHistory: (matchId: string) =>
    request<{ messages: ChatMessage[] }>(`/api/matches/${matchId}/chat`),

  sendChatMessage: (matchId: string, text: string) =>
    request<ChatMessage>(`/api/matches/${matchId}/chat`, {
      method: "POST",
      body: JSON.stringify({ text }),
    }),

  askMatch: (matchId: string, question: string) =>
    request<AskMatchResponse>(`/api/matches/${matchId}/ask`, {
      method: "POST",
      body: JSON.stringify({ question }),
    }),

  simulateStep: (matchId: string, steps = 1) =>
    request<{ simulated: number }>(`/api/matches/${matchId}/simulate`, {
      method: "POST",
      body: JSON.stringify({ steps }),
    }),

  getVapidPublicKey: () =>
    request<{ enabled: boolean; public_key: string }>("/api/push/vapid-public-key"),

  subscribePush: (payload: {
    endpoint: string;
    keys: { p256dh: string; auth: string };
    match_id: string;
    notify_wickets: boolean;
    notify_innings: boolean;
  }) =>
    request<{ subscribed: boolean }>("/api/push/subscribe", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  unsubscribePush: (endpoint: string) =>
    request<{ unsubscribed: boolean }>("/api/push/unsubscribe", {
      method: "POST",
      body: JSON.stringify({ endpoint }),
    }),
};
