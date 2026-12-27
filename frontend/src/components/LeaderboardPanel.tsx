import { useQuery } from "@tanstack/react-query";
import { Award, Medal, Trophy } from "lucide-react";
import { api } from "../services/api";
import { useAuthStore } from "../stores/useAuthStore";
import { useMatchStore } from "../stores/useMatchStore";

interface LeaderboardPanelProps {
  matchId: string;
}

export function LeaderboardPanel({ matchId }: LeaderboardPanelProps) {
  const user = useAuthStore((s) => s.user);
  const liveEntries = useMatchStore((s) => s.liveLeaderboard);

  const query = useQuery({
    queryKey: ["leaderboard", matchId, user?.id],
    queryFn: () => api.getLeaderboard(matchId),
    refetchInterval: 10000,
  });

  const entries = liveEntries || query.data?.entries || [];
  const currentUserEntry = query.data?.current_user;
  const topThree = entries.slice(0, 3);

  return (
    <div className="space-y-4">
      {currentUserEntry && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-electric-500/30 bg-electric-500/10 px-4 py-3 text-xs">
          <div className="flex items-center gap-2 font-semibold">
            <Award className="h-4 w-4 text-electric-500" />
            <span>
              Your Rank: <strong className="font-mono">#{currentUserEntry.rank}</strong>
            </span>
          </div>
          <div className="flex items-center gap-4 font-mono">
            <span>
              Points: <strong>{currentUserEntry.total_points}</strong>
            </span>
            <span>
              Accuracy: <strong>{currentUserEntry.accuracy_pct.toFixed(1)}%</strong>
            </span>
          </div>
        </div>
      )}

      {topThree.length > 0 && (
        <div className="grid gap-3 sm:grid-cols-3">
          {topThree.map((entry, idx) => (
            <div
              key={entry.user_id}
              className="rounded-xl border border-slate-200 bg-white p-4 dark:border-navy-700/80 dark:bg-navy-900"
            >
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-1.5 font-mono text-xs font-bold">
                  {idx === 0 ? (
                    <Trophy className="h-4 w-4 text-amber-400" />
                  ) : (
                    <Medal
                      className={`h-4 w-4 ${idx === 1 ? "text-slate-300" : "text-amber-600"}`}
                    />
                  )}
                  #{entry.rank}
                </span>
                <span className="font-mono text-xs font-bold text-emerald-500">
                  {entry.total_points} pts
                </span>
              </div>
              <p className="mt-2 truncate text-sm font-bold">{entry.name}</p>
              <p className="mt-0.5 text-[11px] text-slate-500 dark:text-slate-400">
                {entry.correct_predictions}/{entry.scored_predictions} exact ·{" "}
                {entry.accuracy_pct.toFixed(1)}%
              </p>
            </div>
          ))}
        </div>
      )}

      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-navy-700/80 dark:bg-navy-900">
        <div className="border-b border-slate-200 px-4 py-3 dark:border-navy-800">
          <h3 className="text-sm font-bold">Live Fan Standings</h3>
        </div>
        {entries.length === 0 ? (
          <div className="p-8 text-center text-xs text-slate-400">
            No predictions scored yet. Be the first to top the leaderboard!
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs sm:text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase text-slate-500 dark:border-navy-800 dark:bg-navy-850 dark:text-slate-400">
                <tr>
                  <th className="px-4 py-2.5">Rank</th>
                  <th className="px-3 py-2.5">Fan</th>
                  <th className="px-3 py-2.5 text-right">Picks</th>
                  <th className="px-3 py-2.5 text-right">Accuracy</th>
                  <th className="px-4 py-2.5 text-right">Points</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-navy-800">
                {entries.map((entry) => {
                  const isMe = user?.id === entry.user_id;
                  return (
                    <tr
                      key={entry.user_id}
                      className={isMe ? "bg-electric-500/10" : undefined}
                    >
                      <td className="px-4 py-2.5 font-mono font-bold">#{entry.rank}</td>
                      <td className="px-3 py-2.5 font-semibold">
                        {entry.name}
                        {isMe && (
                          <span className="ml-1.5 text-[10px] font-bold uppercase text-electric-400">
                            (You)
                          </span>
                        )}
                      </td>
                      <td className="px-3 py-2.5 text-right font-mono text-slate-500">
                        {entry.total_predictions}
                      </td>
                      <td className="px-3 py-2.5 text-right font-mono text-slate-500">
                        {entry.accuracy_pct.toFixed(1)}%
                      </td>
                      <td className="px-4 py-2.5 text-right font-mono font-bold text-emerald-500">
                        {entry.total_points}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
