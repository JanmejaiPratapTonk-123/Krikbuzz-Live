import { MapPin, Sparkles, Trophy } from "lucide-react";
import { useMatchStore } from "../stores/useMatchStore";
import type { BallEvent, MatchDetail } from "../types/match";

interface ScoreHeroProps {
  match: MatchDetail;
  isOfflineFallback?: boolean;
}

function ballBadgeClass(ball: BallEvent): string {
  if (ball.is_wicket) {
    return "bg-rose-500 text-white ring-rose-400/50";
  }
  if (ball.is_six) {
    return "bg-emerald-500 text-white ring-emerald-400/50";
  }
  if (ball.is_four) {
    return "bg-electric-500 text-white ring-blue-400/50";
  }
  if (ball.extra_type) {
    return "bg-amber-500/20 text-amber-400 ring-amber-500/40";
  }
  if (ball.runs_off_bat === 0) {
    return "bg-slate-200 text-slate-600 dark:bg-navy-800 dark:text-slate-400 ring-transparent";
  }
  return "bg-slate-100 text-slate-900 dark:bg-navy-800 dark:text-slate-100 ring-slate-300/50 dark:ring-navy-700";
}

export function ScoreHero({ match, isOfflineFallback }: ScoreHeroProps) {
  const liveBalls = useMatchStore((s) => s.balls);
  const bannerNotice = useMatchStore((s) => s.bannerNotice);

  const balls = liveBalls.length > 0 ? liveBalls : match.recent_balls;
  const latestBall = balls[balls.length - 1];
  const recentWindow = balls.slice(-12);

  const activeCycleBalls = balls.filter((b) => b.game_cycle === match.game_cycle);
  const lastOverNum =
    latestBall && latestBall.legal_ball_number > 0 && latestBall.legal_ball_number % 6 === 0
      ? latestBall.over
      : Math.max(1, match.current_over_number - 1);
  const lastOverBalls = activeCycleBalls.filter(
    (b) => b.innings === match.current_innings && b.over === lastOverNum
  );
  const lastOverRuns = lastOverBalls.reduce((acc, b) => acc + b.total_runs, 0);

  const batTeam = match.batting_team || match.team1;
  const bowlTeam = match.bowling_team || match.team2;
  const runsNeeded =
    match.target_runs !== null ? Math.max(0, match.target_runs - match.score_runs) : null;

  return (
    <section
      aria-label="Live Match Scoreboard"
      className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm dark:border-navy-700/80 dark:bg-navy-900 sm:p-6"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500 dark:text-slate-400">
        <div className="flex flex-wrap items-center gap-2">
          <span className="rounded-md bg-slate-100 px-2 py-0.5 font-semibold text-slate-700 dark:bg-navy-800 dark:text-slate-300">
            {match.format} · Cycle #{match.game_cycle}
          </span>
          <span className="inline-flex items-center gap-1">
            <MapPin className="h-3.5 w-3.5" />
            {match.venue}
          </span>
        </div>
        <span className="font-mono text-[11px]">
          Innings {match.current_innings}/2 · seq #{match.last_seq}
        </span>
      </div>

      {isOfflineFallback && (
        <div className="mt-3 rounded-xl border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs font-medium text-amber-400">
          Showing cached offline scorecard snapshot. Updates will resume automatically when online.
        </div>
      )}

      {bannerNotice && (
        <div className="mt-3 flex items-center gap-2 rounded-xl border border-electric-500/30 bg-electric-500/10 px-3.5 py-2 text-xs font-semibold text-electric-500">
          <Sparkles className="h-4 w-4 shrink-0" />
          <span>{bannerNotice}</span>
        </div>
      )}

      <div className="mt-4 grid gap-5 lg:grid-cols-12 lg:items-center">
        {/* Primary score block */}
        <div className="lg:col-span-6">
          <div className="flex items-center gap-3">
            <span className="text-3xl" aria-hidden="true">
              {batTeam.flag_emoji}
            </span>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-xl font-extrabold tracking-tight sm:text-2xl">
                  {batTeam.name}
                </h1>
                <span className="text-xs font-semibold text-slate-400">
                  vs {bowlTeam.flag_emoji} {bowlTeam.short_name}
                </span>
              </div>
              <div className="mt-1 flex items-baseline gap-3">
                <span className="font-mono text-4xl font-extrabold tracking-tight sm:text-5xl">
                  {match.score_runs}/{match.score_wickets}
                </span>
                <span className="font-mono text-lg font-semibold text-slate-500 dark:text-slate-400">
                  ({match.overs_display} / {match.overs_per_innings} ov)
                </span>
              </div>
            </div>
          </div>

          <div className="mt-4 flex flex-wrap items-center gap-3 text-xs font-medium">
            <span className="rounded-lg bg-slate-100 px-2.5 py-1.5 dark:bg-navy-800">
              CRR <strong className="font-mono">{match.crr.toFixed(2)}</strong>
            </span>
            {match.target_runs !== null && (
              <span className="rounded-lg bg-slate-100 px-2.5 py-1.5 dark:bg-navy-800">
                Target <strong className="font-mono">{match.target_runs}</strong>
              </span>
            )}
            {match.rrr !== null && (
              <span className="rounded-lg bg-electric-500/10 px-2.5 py-1.5 text-electric-500">
                RRR <strong className="font-mono">{match.rrr.toFixed(2)}</strong>
              </span>
            )}
            {match.status === "completed" && match.result_text ? (
              <span className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500/15 px-3 py-1.5 font-semibold text-emerald-400">
                <Trophy className="h-3.5 w-3.5" />
                {match.result_text}
              </span>
            ) : runsNeeded !== null ? (
              <span className="text-slate-600 dark:text-slate-300">
                Need <strong className="font-mono">{runsNeeded}</strong> runs from{" "}
                <strong className="font-mono">{match.remaining_balls}</strong> balls
              </span>
            ) : (
              <span className="text-slate-500 dark:text-slate-400">
                1st Innings · {match.remaining_balls} balls remaining
              </span>
            )}
          </div>
        </div>

        {/* Crease batters & current bowler */}
        <div className="grid gap-3 sm:grid-cols-2 lg:col-span-6">
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 dark:border-navy-700/70 dark:bg-navy-850">
            <div className="flex items-center justify-between text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              <span>At the Crease</span>
              {match.current_partnership && (
                <span className="font-mono text-slate-500 dark:text-slate-300">
                  P&apos;ship {match.current_partnership.runs} ({match.current_partnership.balls})
                </span>
              )}
            </div>
            <div className="mt-2.5 space-y-2 text-sm">
              {[
                { player: match.striker, onStrike: true },
                { player: match.non_striker, onStrike: false },
              ].map(({ player, onStrike }) =>
                player ? (
                  <div key={player.player_id} className="flex items-center justify-between">
                    <span className="font-semibold">
                      {player.name}
                      {onStrike && (
                        <span className="ml-1 text-emerald-500" title="On strike">
                          *
                        </span>
                      )}
                    </span>
                    <span className="font-mono text-xs text-slate-600 dark:text-slate-300">
                      <strong>{player.runs}</strong> ({player.balls}) · SR{" "}
                      {player.strike_rate.toFixed(0)}
                    </span>
                  </div>
                ) : null
              )}
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 dark:border-navy-700/70 dark:bg-navy-850">
            <div className="flex items-center justify-between text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              <span>Current Bowler</span>
              {lastOverBalls.length > 0 && (
                <span className="font-mono text-slate-500 dark:text-slate-300">
                  Ov {lastOverNum}: {lastOverRuns}r
                </span>
              )}
            </div>
            {match.current_bowler ? (
              <div className="mt-2.5">
                <div className="flex items-center justify-between text-sm">
                  <span className="font-semibold">{match.current_bowler.name}</span>
                  <span className="font-mono text-xs text-slate-600 dark:text-slate-300">
                    <strong>
                      {match.current_bowler.wickets}/{match.current_bowler.runs}
                    </strong>{" "}
                    ({match.current_bowler.overs_display})
                  </span>
                </div>
                <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                  Econ {match.current_bowler.economy.toFixed(2)} · Maidens{" "}
                  {match.current_bowler.maidens}
                </p>
              </div>
            ) : (
              <p className="mt-2.5 text-xs text-slate-400">Waiting for delivery...</p>
            )}
          </div>
        </div>
      </div>

      {/* Recent deliveries strip */}
      <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 pt-3.5 dark:border-navy-800">
        <div className="flex flex-wrap items-center gap-1.5" aria-label="Recent deliveries">
          <span className="mr-1 text-xs font-semibold uppercase tracking-wider text-slate-400">
            Recent
          </span>
          {recentWindow.length === 0 ? (
            <span className="text-xs text-slate-400">Match starting...</span>
          ) : (
            recentWindow.map((b) => (
              <span
                key={b.seq}
                title={`Over ${b.overs_display}: ${b.commentary || b.event_label}`}
                className={`inline-flex h-7 min-w-[28px] items-center justify-center rounded-full px-1.5 font-mono text-xs font-bold ring-1 ${ballBadgeClass(b)}`}
              >
                {b.event_label}
              </span>
            ))
          )}
        </div>
        {latestBall?.commentary && (
          <p className="max-w-xl truncate text-xs text-slate-600 dark:text-slate-300">
            {latestBall.commentary}
          </p>
        )}
      </div>
    </section>
  );
}
