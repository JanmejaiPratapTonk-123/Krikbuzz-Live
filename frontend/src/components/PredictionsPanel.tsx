import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Lock, Target } from "lucide-react";
import { api, ApiError } from "../services/api";
import { useAuthStore } from "../stores/useAuthStore";
import type { PredictionBucket } from "../types/match";

interface PredictionsPanelProps {
  matchId: string;
  onOpenAuth: () => void;
}

const BUCKETS: { value: PredictionBucket; label: string; desc: string }[] = [
  { value: "0-5", label: "0–5 Runs", desc: "Tight bowling" },
  { value: "6-10", label: "6–10 Runs", desc: "Steady scoring" },
  { value: "11+", label: "11+ Runs", desc: "Big over" },
];

export function PredictionsPanel({ matchId, onOpenAuth }: PredictionsPanelProps) {
  const user = useAuthStore((s) => s.user);
  const queryClient = useQueryClient();
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const leaderboardQuery = useQuery({
    queryKey: ["leaderboard", matchId],
    queryFn: () => api.getLeaderboard(matchId),
    refetchInterval: 8000,
  });

  const myPredsQuery = useQuery({
    queryKey: ["my-predictions", matchId, user?.id],
    queryFn: () => api.getMyPredictions(matchId),
    enabled: Boolean(user),
  });

  const mutation = useMutation({
    mutationFn: ({
      innings,
      over,
      bucket,
    }: {
      innings: number;
      over: number;
      bucket: PredictionBucket;
    }) => api.submitPrediction(matchId, innings, over, bucket),
    onSuccess: (pred) => {
      setFeedback({
        type: "ok",
        text: `Locked in "${pred.bucket}" for Innings ${pred.innings}, Over ${pred.over}!`,
      });
      queryClient.invalidateQueries({ queryKey: ["leaderboard", matchId] });
      queryClient.invalidateQueries({ queryKey: ["my-predictions", matchId] });
    },
    onError: (err) => {
      setFeedback({
        type: "err",
        text: err instanceof ApiError ? err.message : "Could not submit prediction.",
      });
    },
  });

  const upcoming = myPredsQuery.data?.upcoming || leaderboardQuery.data?.upcoming;
  const predictions = myPredsQuery.data?.predictions || [];

  return (
    <div className="space-y-4">
      <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-navy-700/80 dark:bg-navy-900">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Target className="h-4 w-4 text-electric-500" />
            <h3 className="text-sm font-bold">Predict the Upcoming Over</h3>
          </div>
          <span className="text-xs text-slate-500 dark:text-slate-400">
            Exact: <strong className="text-emerald-500">+10 pts</strong> · Adjacent:{" "}
            <strong className="text-electric-400">+3 pts</strong>
          </span>
        </div>

        {!user ? (
          <div className="mt-4 rounded-xl border border-dashed border-slate-300 p-4 text-center dark:border-navy-700">
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Sign in as a fan to predict upcoming over runs and climb the live leaderboard.
            </p>
            <button
              type="button"
              onClick={onOpenAuth}
              className="mt-3 rounded-lg bg-electric-500 px-4 py-2 text-xs font-semibold text-white hover:bg-electric-400"
            >
              Sign In to Predict
            </button>
          </div>
        ) : !upcoming || !upcoming.is_open ? (
          <div className="mt-4 flex items-center gap-2 rounded-xl bg-slate-100 p-4 text-xs text-slate-500 dark:bg-navy-850 dark:text-slate-400">
            <Lock className="h-4 w-4 shrink-0" />
            <span>Prediction window temporarily locked between innings or match restart.</span>
          </div>
        ) : (
          <div className="mt-4">
            <div className="flex items-center justify-between text-xs">
              <span className="font-semibold text-slate-700 dark:text-slate-200">
                Innings {upcoming.innings} · Over {upcoming.over} (Cycle #{upcoming.game_cycle})
              </span>
              {upcoming.already_predicted ? (
                <span className="inline-flex items-center gap-1 font-semibold text-emerald-500">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  Picked {upcoming.user_bucket}
                </span>
              ) : (
                <span className="font-semibold text-emerald-500">Open before ball 1</span>
              )}
            </div>

            <div className="mt-3 grid grid-cols-3 gap-2.5">
              {BUCKETS.map((b) => {
                const picked = upcoming.already_predicted && upcoming.user_bucket === b.value;
                return (
                  <button
                    key={b.value}
                    type="button"
                    disabled={upcoming.already_predicted || mutation.isPending}
                    onClick={() =>
                      mutation.mutate({
                        innings: upcoming.innings,
                        over: upcoming.over,
                        bucket: b.value,
                      })
                    }
                    className={`rounded-xl border p-3 text-left transition-all ${
                      picked
                        ? "border-emerald-500 bg-emerald-500/15 ring-1 ring-emerald-500"
                        : upcoming.already_predicted
                        ? "cursor-not-allowed border-slate-200 bg-slate-50 opacity-60 dark:border-navy-800 dark:bg-navy-850"
                        : "border-slate-200 bg-slate-50 hover:border-electric-500 hover:bg-electric-500/10 dark:border-navy-700 dark:bg-navy-850"
                    }`}
                  >
                    <div className="font-mono text-sm font-bold">{b.label}</div>
                    <div className="mt-0.5 text-[11px] text-slate-500 dark:text-slate-400">
                      {b.desc}
                    </div>
                  </button>
                );
              })}
            </div>
          </div>
        )}

        {feedback && (
          <div
            className={`mt-3 rounded-xl px-3.5 py-2 text-xs font-medium ${
              feedback.type === "ok"
                ? "bg-emerald-500/10 text-emerald-400"
                : "bg-rose-500/10 text-rose-400"
            }`}
          >
            {feedback.text}
          </div>
        )}
      </div>

      {user && (
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-navy-700/80 dark:bg-navy-900">
          <div className="border-b border-slate-200 px-4 py-3 dark:border-navy-800">
            <h4 className="text-sm font-bold">Your Prediction History</h4>
          </div>
          {predictions.length === 0 ? (
            <div className="p-6 text-center text-xs text-slate-400">
              No predictions submitted yet. Pick a bucket above before the next over begins!
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase text-slate-500 dark:border-navy-800 dark:bg-navy-850 dark:text-slate-400">
                  <tr>
                    <th className="px-4 py-2">Over</th>
                    <th className="px-3 py-2">Pick</th>
                    <th className="px-3 py-2">Actual</th>
                    <th className="px-4 py-2 text-right">Points</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-navy-800">
                  {predictions.map((p) => (
                    <tr key={p.id}>
                      <td className="px-4 py-2.5 font-mono">
                        C{p.game_cycle} · Inn {p.innings} Ov {p.over}
                      </td>
                      <td className="px-3 py-2.5 font-mono font-semibold">{p.bucket}</td>
                      <td className="px-3 py-2.5 font-mono">
                        {p.is_scored ? `${p.actual_runs} (${p.actual_bucket})` : "Pending"}
                      </td>
                      <td className="px-4 py-2.5 text-right font-mono font-bold">
                        {p.is_scored ? (
                          <span
                            className={
                              p.points_awarded === 10
                                ? "text-emerald-500"
                                : p.points_awarded === 3
                                ? "text-electric-400"
                                : "text-slate-400"
                            }
                          >
                            +{p.points_awarded}
                          </span>
                        ) : (
                          "—"
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
