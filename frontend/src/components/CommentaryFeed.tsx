import { Sparkles } from "lucide-react";
import { useMatchStore } from "../stores/useMatchStore";
import type { BallEvent, InningsSummary } from "../types/match";

interface CommentaryFeedProps {
  recentBallsFallback: BallEvent[];
  inningsSummaries: InningsSummary[];
}

export function CommentaryFeed({
  recentBallsFallback,
  inningsSummaries,
}: CommentaryFeedProps) {
  const liveBalls = useMatchStore((s) => s.balls);
  const balls = (liveBalls.length > 0 ? liveBalls : recentBallsFallback)
    .slice()
    .reverse();

  return (
    <div className="space-y-4">
      {inningsSummaries.length > 0 && (
        <div className="space-y-3">
          {inningsSummaries.map((s) => (
            <div
              key={`${s.game_cycle}-${s.innings_number}`}
              className="rounded-xl border border-electric-500/30 bg-electric-500/5 p-4"
            >
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-electric-500">
                  <Sparkles className="h-3.5 w-3.5" />
                  Innings {s.innings_number} AI Summary
                </span>
                <span className="text-[11px] uppercase text-slate-400">{s.source}</span>
              </div>
              <p className="mt-1.5 text-sm font-medium">{s.summary_text}</p>
              <ul className="mt-2.5 space-y-1 text-xs text-slate-600 dark:text-slate-300">
                {s.highlights.map((h, i) => (
                  <li key={i} className="flex items-start gap-2">
                    <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-emerald-400" />
                    <span>{h}</span>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      )}

      <div className="divide-y divide-slate-200 rounded-xl border border-slate-200 bg-white dark:divide-navy-800 dark:border-navy-700/80 dark:bg-navy-900">
        {balls.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-400">
            Waiting for the next delivery...
          </div>
        ) : (
          balls.map((ball) => (
            <article
              key={ball.seq}
              className="flex items-start gap-3.5 px-4 py-3.5 transition-colors hover:bg-slate-50 dark:hover:bg-navy-850/60"
            >
              <div className="flex w-14 shrink-0 flex-col items-center gap-1">
                <span className="font-mono text-xs font-semibold text-slate-500 dark:text-slate-400">
                  {ball.overs_display}
                </span>
                <span
                  className={`inline-flex h-7 min-w-[32px] items-center justify-center rounded-lg px-1.5 font-mono text-xs font-bold ${
                    ball.is_wicket
                      ? "bg-rose-500 text-white"
                      : ball.is_six
                      ? "bg-emerald-500 text-white"
                      : ball.is_four
                      ? "bg-electric-500 text-white"
                      : ball.extra_type
                      ? "bg-amber-500/20 text-amber-400"
                      : "bg-slate-100 text-slate-700 dark:bg-navy-800 dark:text-slate-200"
                  }`}
                >
                  {ball.event_label}
                </span>
              </div>

              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500 dark:text-slate-400">
                  <span>
                    <strong className="text-slate-800 dark:text-slate-200">
                      {ball.bowler_name}
                    </strong>{" "}
                    to{" "}
                    <strong className="text-slate-800 dark:text-slate-200">
                      {ball.batter_name}
                    </strong>
                  </span>
                  <div className="flex items-center gap-2 font-mono text-[11px]">
                    {ball.commentary_source === "gemini" && (
                      <span className="rounded bg-electric-500/10 px-1.5 py-0.5 text-[10px] font-semibold text-electric-400">
                        AI
                      </span>
                    )}
                    <span>
                      {ball.score_runs}/{ball.score_wickets}
                    </span>
                  </div>
                </div>
                <p className="mt-1 text-sm leading-relaxed text-slate-700 dark:text-slate-200">
                  {ball.commentary || `${ball.batter_name} plays ${ball.bowler_name} for ${ball.total_runs}.`}
                </p>
              </div>
            </article>
          ))
        )}
      </div>
    </div>
  );
}
