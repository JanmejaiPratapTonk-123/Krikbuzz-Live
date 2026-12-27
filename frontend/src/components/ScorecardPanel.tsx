import { useState } from "react";
import type { InningsScorecard } from "../types/match";

interface ScorecardPanelProps {
  scorecards: InningsScorecard[];
  currentInnings: number;
}

export function ScorecardPanel({ scorecards, currentInnings }: ScorecardPanelProps) {
  const [selectedInnings, setSelectedInnings] = useState<number>(currentInnings);

  const active =
    scorecards.find((s) => s.innings_number === selectedInnings) ||
    scorecards[scorecards.length - 1];

  if (!active) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-400 dark:border-navy-700 dark:bg-navy-900">
        Scorecard will appear once play begins.
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {scorecards.length > 1 && (
        <div className="flex gap-2">
          {scorecards.map((sc) => (
            <button
              key={sc.innings_number}
              type="button"
              onClick={() => setSelectedInnings(sc.innings_number)}
              className={`rounded-xl px-3.5 py-2 text-xs font-semibold transition-colors ${
                active.innings_number === sc.innings_number
                  ? "bg-electric-500 text-white"
                  : "border border-slate-200 bg-white text-slate-600 hover:bg-slate-50 dark:border-navy-700 dark:bg-navy-900 dark:text-slate-300"
              }`}
            >
              {sc.batting_team.flag_emoji} {sc.batting_team.short_name} {sc.total_runs}/{sc.wickets}{" "}
              ({sc.overs_display})
            </button>
          ))}
        </div>
      )}

      {/* Batting Table */}
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-navy-700/80 dark:bg-navy-900">
        <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3 dark:border-navy-800">
          <h3 className="text-sm font-bold">
            {active.batting_team.flag_emoji} {active.batting_team.name} Batting
          </h3>
          <span className="font-mono text-xs font-semibold text-slate-500 dark:text-slate-400">
            {active.total_runs}/{active.wickets} ({active.overs_display} ov)
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs sm:text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase tracking-wider text-slate-500 dark:border-navy-800 dark:bg-navy-850 dark:text-slate-400">
              <tr>
                <th className="px-4 py-2.5">Batter</th>
                <th className="px-3 py-2.5 text-right">R</th>
                <th className="px-3 py-2.5 text-right">B</th>
                <th className="hidden px-3 py-2.5 text-right sm:table-cell">4s</th>
                <th className="hidden px-3 py-2.5 text-right sm:table-cell">6s</th>
                <th className="px-4 py-2.5 text-right">SR</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-navy-800">
              {active.batters
                .filter((b) => b.did_bat)
                .map((b) => (
                  <tr key={b.player_id}>
                    <td className="px-4 py-2.5">
                      <div className="font-semibold">
                        {b.name}
                        {b.is_captain && <span className="ml-1 text-xs text-slate-400">(c)</span>}
                        {b.is_keeper && <span className="ml-1 text-xs text-slate-400">(wk)</span>}
                      </div>
                      <div
                        className={`text-[11px] ${
                          b.is_out
                            ? "text-slate-500 dark:text-slate-400"
                            : "font-medium text-emerald-500"
                        }`}
                      >
                        {b.dismissal_text || "not out"}
                      </div>
                    </td>
                    <td className="px-3 py-2.5 text-right font-mono font-bold">{b.runs}</td>
                    <td className="px-3 py-2.5 text-right font-mono text-slate-500">{b.balls}</td>
                    <td className="hidden px-3 py-2.5 text-right font-mono text-slate-500 sm:table-cell">
                      {b.fours}
                    </td>
                    <td className="hidden px-3 py-2.5 text-right font-mono text-slate-500 sm:table-cell">
                      {b.sixes}
                    </td>
                    <td className="px-4 py-2.5 text-right font-mono text-slate-500">
                      {b.strike_rate.toFixed(1)}
                    </td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-200 bg-slate-50 px-4 py-2.5 text-xs dark:border-navy-800 dark:bg-navy-850">
          <span className="text-slate-500 dark:text-slate-400">
            Extras: <strong className="text-slate-800 dark:text-slate-200">{active.extras_total}</strong>{" "}
            (wd {active.wides}, nb {active.no_balls})
          </span>
          <span className="font-mono font-semibold">
            Total: {active.total_runs}/{active.wickets} (CRR {active.crr.toFixed(2)})
          </span>
        </div>
      </div>

      {/* Bowling Table */}
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white dark:border-navy-700/80 dark:bg-navy-900">
        <div className="border-b border-slate-200 px-4 py-3 dark:border-navy-800">
          <h3 className="text-sm font-bold">
            {active.bowling_team.flag_emoji} {active.bowling_team.name} Bowling
          </h3>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs sm:text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase tracking-wider text-slate-500 dark:border-navy-800 dark:bg-navy-850 dark:text-slate-400">
              <tr>
                <th className="px-4 py-2.5">Bowler</th>
                <th className="px-3 py-2.5 text-right">O</th>
                <th className="px-3 py-2.5 text-right">M</th>
                <th className="px-3 py-2.5 text-right">R</th>
                <th className="px-3 py-2.5 text-right">W</th>
                <th className="px-4 py-2.5 text-right">Econ</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-navy-800">
              {active.bowlers.map((bw) => (
                <tr key={bw.player_id}>
                  <td className="px-4 py-2.5 font-semibold">{bw.name}</td>
                  <td className="px-3 py-2.5 text-right font-mono">{bw.overs_display}</td>
                  <td className="px-3 py-2.5 text-right font-mono text-slate-500">{bw.maidens}</td>
                  <td className="px-3 py-2.5 text-right font-mono">{bw.runs}</td>
                  <td className="px-3 py-2.5 text-right font-mono font-bold text-emerald-500">
                    {bw.wickets}
                  </td>
                  <td className="px-4 py-2.5 text-right font-mono text-slate-500">
                    {bw.economy.toFixed(2)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Fall of Wickets & Partnerships */}
      <div className="grid gap-4 md:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-navy-700/80 dark:bg-navy-900">
          <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            Fall of Wickets
          </h4>
          {active.fall_of_wickets.length === 0 ? (
            <p className="mt-2 text-xs text-slate-400">No wickets fallen yet.</p>
          ) : (
            <div className="mt-2.5 flex flex-wrap gap-2">
              {active.fall_of_wickets.map((f) => (
                <span
                  key={f.wicket_number}
                  className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs dark:border-navy-700 dark:bg-navy-850"
                >
                  <strong className="font-mono">
                    {f.score_runs}/{f.wicket_number}
                  </strong>{" "}
                  {f.player_name} ({f.overs_display})
                </span>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4 dark:border-navy-700/80 dark:bg-navy-900">
          <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            Partnerships
          </h4>
          {active.partnerships.length === 0 ? (
            <p className="mt-2 text-xs text-slate-400">Opening partnership in progress.</p>
          ) : (
            <ul className="mt-2.5 space-y-1.5 text-xs">
              {active.partnerships.map((p, idx) => (
                <li key={idx} className="flex items-center justify-between">
                  <span className="text-slate-700 dark:text-slate-300">
                    {p.batter1_name} &amp; {p.batter2_name}
                  </span>
                  <span className="font-mono font-semibold">
                    {p.runs} ({p.balls})
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}
