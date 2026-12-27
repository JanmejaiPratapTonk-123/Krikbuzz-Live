import { create } from "zustand";
import type { BallEvent, ChatMessage, LeaderboardEntry } from "../types/match";

export type ConnectionState = "connecting" | "live" | "reconnecting" | "offline";

interface LiveMatchState {
  connectionState: ConnectionState;
  lastSeq: number;
  lastUpdatedAt: string | null;
  balls: BallEvent[];
  chatMessages: ChatMessage[];
  liveLeaderboard: LeaderboardEntry[] | null;
  bannerNotice: string | null;
  setConnectionState: (state: ConnectionState) => void;
  setLastUpdatedAt: (iso: string) => void;
  seedBalls: (balls: BallEvent[]) => void;
  upsertBall: (ball: BallEvent) => void;
  updateCommentary: (seq: number, text: string, source: string) => void;
  setChatHistory: (messages: ChatMessage[]) => void;
  appendChatMessage: (msg: ChatMessage) => void;
  setLiveLeaderboard: (entries: LeaderboardEntry[]) => void;
  setBannerNotice: (notice: string | null) => void;
}

export const useMatchStore = create<LiveMatchState>((set) => ({
  connectionState: "connecting",
  lastSeq: 0,
  lastUpdatedAt: null,
  balls: [],
  chatMessages: [],
  liveLeaderboard: null,
  bannerNotice: null,

  setConnectionState: (connectionState) => set({ connectionState }),
  setLastUpdatedAt: (lastUpdatedAt) => set({ lastUpdatedAt }),

  seedBalls: (incoming) =>
    set((state) => {
      const bySeq = new Map<number, BallEvent>();
      for (const b of state.balls) bySeq.set(b.seq, b);
      for (const b of incoming) bySeq.set(b.seq, b);
      const merged = Array.from(bySeq.values())
        .sort((a, b) => a.seq - b.seq)
        .slice(-150);
      const maxSeq = merged.length > 0 ? merged[merged.length - 1].seq : state.lastSeq;
      return { balls: merged, lastSeq: Math.max(state.lastSeq, maxSeq) };
    }),

  upsertBall: (ball) =>
    set((state) => {
      const idx = state.balls.findIndex((b) => b.seq === ball.seq);
      let next: BallEvent[];
      if (idx >= 0) {
        next = [...state.balls];
        next[idx] = { ...next[idx], ...ball };
      } else {
        next = [...state.balls, ball].sort((a, b) => a.seq - b.seq).slice(-150);
      }
      return {
        balls: next,
        lastSeq: Math.max(state.lastSeq, ball.seq),
        lastUpdatedAt: new Date().toISOString(),
      };
    }),

  updateCommentary: (seq, text, source) =>
    set((state) => {
      const idx = state.balls.findIndex((b) => b.seq === seq);
      if (idx < 0) return state;
      const next = [...state.balls];
      next[idx] = { ...next[idx], commentary: text, commentary_source: source };
      return { balls: next };
    }),

  setChatHistory: (messages) => set({ chatMessages: messages }),

  appendChatMessage: (msg) =>
    set((state) => {
      if (state.chatMessages.some((m) => m.id === msg.id)) {
        return state;
      }
      return { chatMessages: [...state.chatMessages, msg].slice(-120) };
    }),

  setLiveLeaderboard: (entries) => set({ liveLeaderboard: entries }),
  setBannerNotice: (bannerNotice) => set({ bannerNotice }),
}));
