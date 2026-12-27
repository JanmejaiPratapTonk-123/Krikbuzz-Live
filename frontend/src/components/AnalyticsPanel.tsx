import { useMatchStore } from "../stores/useMatchStore";
import type { BallEvent, InningsScorecard } from "../types/match";

interface AnalyticsPanelProps {
  scorecards: InningsScorecard[];
  recentBallsFallback: BallEvent[];
  gameCycle: number;
}

export function AnalyticsPanel({
  scorecards,
  recentBallsFallback,
  gameCycle,
}: AnalyticsPanelProps) {
  const liveBalls = useMatchStore((s) => s.balls);
  const allBalls = (liveBalls.length > 0 ? liveBalls : recentBallsFallback).filter(
    (b) => b.game_cycle === gameCycle
  );

  const inn1 = scorecards.find((s) => s.innings_number === 1);
  const inn2 = scorecards.find((s) => s.innings_number === 2);

  const maxOver = Math.max(
    1,
    ...scorecards.flatMap((sc) => Object.keys(sc.overs_runs).map((k) => Number(k) || 0))
  );
  const oversList = Array.from({ length: maxOver }, (_, i) => i + 1);

  const maxRunsInOver = Math.max(
    12,
    ...scorecards.flatMap((sc) => Object.values(sc.overs_runs))
  );

  // Cumulative progression points
  const buildCumulative = (sc?: InningsScorecard) => {
    if (!sc) return [];
    let total = 0;
    const pts: { over: number; total: number }[] = [{ over: 0, total: 0 }];
    for (let o = 1; o <= 20; o++) {
      const r = sc.overs_runs[String(o)];
      if (r === undefined) break;
      total += r;
      pts.push({ over: o, total });
    }
    return pts;
  };

  const cum1 = buildCumulative(inn1);
  const cum2 = buildCumulative(inn2);
  const maxCumRuns = Math.max(
    40,
    cum1[cum1.length - 1]?.total || 0,
    cum2[cum2.length - 1]?.total || 0
  );

  const fours = allBalls.filter((b) => b.is_four).length;
  const sixes = allBalls.filter((b) => b.is_six).length;
  const wickets = allBalls.filter((b) => b.is_wicket).length;
  const dots = allBalls.filter((b) => b.total_runs === 0 && !b.is_wicket).length;

  const toPolyline = (pts: { over: number; total: number }[]) =>
    pts
      .map((p) => {
        const x = 30 + (p.over / 20) * 540;
        const y = 175 - (p.total / maxCumRuns) * 150;
        return `${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(" ");

  return (
    <div className="space-y-4">
      {/* Quick boundary & wicket counters */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {[
          { label: "Fours (Recent)", value: fours, accent: "text-electric-400" },
          { label: "Sixes (Recent)", value: sixes, accent: "text-emerald-400" },
          { label: "Dot Balls", value: dots, accent: "text-slate-400" },
          { label: "Wickets", value: wickets, accent: "text-rose-400" },
        ].map((card) => (
          <div
            key={card.label}
            className="rounded-xl border border-slate-200 bg-white p-3.5 dark:border-navy-700/80 dark:bg-navy-900"
          >
            <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              {card.label}
            </div>
            <div className={`mt-1 font-mono text-2xl font-extrabold ${card.accent}`}>
              {card.value}
            </div>
          </div>
        ))}
      </div>

      {/* Over-by-over Manhattan Bar Chart */}
      <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-navy-700/80 dark:bg-navy-900">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-bold">Runs Per Over</h3>
          <div className="flex items-center gap-4 text-xs">
            {inn1 && (
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-sm bg-electric-500" />
                {inn1.batting_team.short_name}
              </span>
            )}
            {inn2 && (
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-sm bg-emerald-500" />
                {inn2.batting_team.short_name}
              </span>
            )}
          </div>
        </div>

        <div className="mt-4 flex h-44 items-end gap-1.5 overflow-x-auto pb-2">
          {oversList.map((ov) => {
            const r1 = inn1?.overs_runs[String(ov)] ?? 0;
            const r2 = inn2?.overs_runs[String(ov)] ?? 0;
            const h1 = Math.max(r1 > 0 ? 6 : 0, (r1 / maxRunsInOver) * 100);
            const h2 = Math.max(r2 > 0 ? 6 : 0, (r2 / maxRunsInOver) * 100);
            return (
              <div key={ov} className="flex min-w-[24px] flex-1 flex-col items-center gap-1">
                <div className="flex h-36 w-full items-end justify-center gap-0.5">
                  {inn1 && inn1.overs_runs[String(ov)] !== undefined && (
                    <div
                      title={`Inn 1 Ov ${ov}: ${r1} runs`}
                      style={{ height: `${h1}%` }}
                      className="w-2.5 rounded-t bg-electric-500 transition-all"
                    />
                  )}
                  {inn2 && inn2.overs_runs[String(ov)] !== undefined && (
                    <div
                      title={`Inn 2 Ov ${ov}: ${r2} runs`}
                      style={{ height: `${h2}%` }}
                      className="w-2.5 rounded-t bg-emerald-500 transition-all"
                    />
                  )}
                </div>
                <span className="font-mono text-[10px] text-slate-400">{ov}</span>
              </div>
            );
          })}
        </div>
      </div>

      {/* Run Progression Line Chart + Wicket Timeline */}
      <div className="grid gap-4 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-navy-700/80 dark:bg-navy-900">
          <h3 className="text-sm font-bold">Run Progression (Worm)</h3>
          <svg viewBox="0 0 600 200" className="mt-3 w-full" role="img" aria-label="Run progression chart">
            <line x1="30" y1="175" x2="570" y2="175" stroke="currentColor" strokeOpacity="0.18" />
            <line x1="30" y1="25" x2="30" y2="175" stroke="currentColor" strokeOpacity="0.18" />
            {cum1.length > 1 && (
              <polyline
                fill="none"
                stroke="#3B82F6"
                strokeWidth="3"
                strokeLinecap="round"
                points={toPolyline(cum1)}
              />
            )}
            {cum2.length > 1 && (
              <polyline
                fill="none"
                stroke="#10B981"
                strokeWidth="3"
                strokeLinecap="round"
                points={toPolyline(cum2)}
              />
            )}
            <text x="30" y="193" fill="currentColor" fontSize="11" opacity="0.55">
              0 ov
            </text>
            <text x="545" y="193" fill="currentColor" fontSize="11" opacity="0.55">
              20 ov
            </text>
            <text x="4" y="30" fill="currentColor" fontSize="11" opacity="0.55">
              {maxCumRuns}
            </text>
          </svg>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-navy-700/80 dark:bg-navy-900">
          <h3 className="text-sm font-bold">Wicket Timeline</h3>
          {scorecards.every((s) => s.fall_of_wickets.length === 0) ? (
            <p className="mt-4 text-xs text-slate-400">No wickets recorded yet in this cycle.</p>
          ) : (
            <div className="mt-3 space-y-3">
              {scorecards.map(
                (sc) =>
                  sc.fall_of_wickets.length > 0 && (
                    <div key={sc.innings_number}>
                      <div className="text-[11px] font-semibold uppercase text-slate-400">
                        {sc.batting_team.short_name} Innings {sc.innings_number}
                      </div>
                      <div className="mt-1.5 flex flex-wrap gap-1.5">
                        {sc.fall_of_wickets.map((f) => (
                          <span
                            key={f.wicket_number}
                            className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-2 py-1 text-[11px]"
                          >
                            <strong className="font-mono text-rose-400">
                              {f.score_runs}/{f.wicket_number}
                            </strong>{" "}
                            {f.player_name} ({f.overs_display})
                          </span>
                        ))}
                      </div>
                    </div>
                  )
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
