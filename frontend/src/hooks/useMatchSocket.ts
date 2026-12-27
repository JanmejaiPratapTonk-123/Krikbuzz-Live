import { useEffect, useRef } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useMatchStore } from "../stores/useMatchStore";
import type { BallEvent, ChatMessage, LeaderboardEntry } from "../types/match";

function buildWsUrl(matchId: string, since?: number): string {
  const configured = (import.meta.env.VITE_WS_BASE_URL || "").replace(/\/$/, "");
  const base =
    configured ||
    `${window.location.protocol === "https:" ? "wss:" : "ws:"}//${window.location.host}`;
  const query = since !== undefined ? `&since=${since}` : "";
  return `${base}/ws?matchId=${encodeURIComponent(matchId)}${query}`;
}

export function useMatchSocket(matchId: string) {
  const queryClient = useQueryClient();
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimerRef = useRef<number | null>(null);
  const attemptRef = useRef(0);
  const unmountedRef = useRef(false);

  const setConnectionState = useMatchStore((s) => s.setConnectionState);
  const upsertBall = useMatchStore((s) => s.upsertBall);
  const updateCommentary = useMatchStore((s) => s.updateCommentary);
  const appendChatMessage = useMatchStore((s) => s.appendChatMessage);
  const setLiveLeaderboard = useMatchStore((s) => s.setLiveLeaderboard);
  const setBannerNotice = useMatchStore((s) => s.setBannerNotice);

  useEffect(() => {
    unmountedRef.current = false;

    const connect = () => {
      if (unmountedRef.current) return;
      if (!navigator.onLine) {
        setConnectionState("offline");
        return;
      }

      const currentLastSeq = useMatchStore.getState().lastSeq;
      const sinceParam = currentLastSeq > 0 ? currentLastSeq : undefined;
      setConnectionState(attemptRef.current > 0 ? "reconnecting" : "connecting");

      const ws = new WebSocket(buildWsUrl(matchId, sinceParam));
      wsRef.current = ws;

      let pingInterval: number | null = null;

      ws.onopen = () => {
        attemptRef.current = 0;
        setConnectionState("live");
        pingInterval = window.setInterval(() => {
          if (ws.readyState === WebSocket.OPEN) {
            ws.send("ping");
          }
        }, 18000);
      };

      ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data);
          switch (msg.type) {
            case "ball": {
              upsertBall(msg as BallEvent);
              queryClient.invalidateQueries({ queryKey: ["match", matchId] });
              if ((msg as BallEvent).ball_in_over === 1) {
                queryClient.invalidateQueries({ queryKey: ["leaderboard", matchId] });
                queryClient.invalidateQueries({ queryKey: ["my-predictions", matchId] });
              }
              break;
            }
            case "commentary": {
              updateCommentary(msg.seq, msg.text, msg.source || "gemini");
              break;
            }
            case "chat": {
              appendChatMessage(msg as ChatMessage);
              break;
            }
            case "leaderboard": {
              setLiveLeaderboard(msg.entries as LeaderboardEntry[]);
              queryClient.invalidateQueries({ queryKey: ["leaderboard", matchId] });
              queryClient.invalidateQueries({ queryKey: ["my-predictions", matchId] });
              break;
            }
            case "innings_end": {
              setBannerNotice(
                `Innings ${msg.innings} complete: ${msg.batting_team} ${msg.total_runs}/${msg.wickets} (${msg.overs_display} ov)`
              );
              queryClient.invalidateQueries({ queryKey: ["match", matchId] });
              break;
            }
            case "innings_summary": {
              queryClient.invalidateQueries({ queryKey: ["match", matchId] });
              break;
            }
            case "match_end": {
              setBannerNotice(msg.result_text || "Match finished!");
              queryClient.invalidateQueries({ queryKey: ["match", matchId] });
              break;
            }
            case "match_restart": {
              setBannerNotice(`New match cycle #${msg.game_cycle} started — ${msg.batting_team} batting first`);
              queryClient.invalidateQueries({ queryKey: ["match", matchId] });
              queryClient.invalidateQueries({ queryKey: ["leaderboard", matchId] });
              queryClient.invalidateQueries({ queryKey: ["my-predictions", matchId] });
              break;
            }
            default:
              break;
          }
        } catch {
          // ignore malformed frames
        }
      };

      ws.onclose = () => {
        if (pingInterval !== null) clearInterval(pingInterval);
        if (unmountedRef.current) return;
        if (!navigator.onLine) {
          setConnectionState("offline");
          return;
        }
        setConnectionState("reconnecting");
        const delay = Math.min(10000, 1000 * Math.pow(1.6, attemptRef.current));
        attemptRef.current += 1;
        reconnectTimerRef.current = window.setTimeout(connect, delay);
      };

      ws.onerror = () => {
        ws.close();
      };
    };

    const handleOnline = () => {
      attemptRef.current = 0;
      queryClient.invalidateQueries({ queryKey: ["match", matchId] });
      if (!wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) {
        connect();
      }
    };

    const handleOffline = () => {
      setConnectionState("offline");
    };

    window.addEventListener("online", handleOnline);
    window.addEventListener("offline", handleOffline);
    connect();

    return () => {
      unmountedRef.current = true;
      window.removeEventListener("online", handleOnline);
      window.removeEventListener("offline", handleOffline);
      if (reconnectTimerRef.current !== null) clearTimeout(reconnectTimerRef.current);
      if (wsRef.current) wsRef.current.close();
    };
  }, [
    matchId,
    queryClient,
    setConnectionState,
    upsertBall,
    updateCommentary,
    appendChatMessage,
    setLiveLeaderboard,
    setBannerNotice,
  ]);
}
