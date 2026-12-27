import { useEffect, useState } from "react";
import { QueryClient, QueryClientProvider, useQuery } from "@tanstack/react-query";
import {
  BarChart3,
  Bot,
  ClipboardList,
  MessageSquare,
  Radio,
  Target,
  Trophy,
} from "lucide-react";
import { AnalyticsPanel } from "./components/AnalyticsPanel";
import { AskMatchPanel } from "./components/AskMatchPanel";
import { AuthModal } from "./components/AuthModal";
import { CommentaryFeed } from "./components/CommentaryFeed";
import { FanChatPanel } from "./components/FanChatPanel";
import { Header } from "./components/Header";
import { LeaderboardPanel } from "./components/LeaderboardPanel";
import { PredictionsPanel } from "./components/PredictionsPanel";
import { ScoreHero } from "./components/ScoreHero";
import { ScorecardPanel } from "./components/ScorecardPanel";
import { useMatchSocket } from "./hooks/useMatchSocket";
import { api, loadOfflineSnapshot } from "./services/api";
import { useMatchStore } from "./stores/useMatchStore";

const MATCH_ID = "demo";
const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 2000,
      retry: 1,
    },
  },
});

type TabKey = "commentary" | "scorecard" | "predictions" | "leaderboard" | "analytics";

const TABS: { key: TabKey; label: string; icon: typeof Radio }[] = [
  { key: "commentary", label: "Commentary", icon: Radio },
  { key: "scorecard", label: "Scorecard", icon: ClipboardList },
  { key: "predictions", label: "Predict", icon: Target },
  { key: "leaderboard", label: "Leaderboard", icon: Trophy },
  { key: "analytics", label: "Analytics", icon: BarChart3 },
];

function MatchCentre() {
  const [authOpen, setAuthOpen] = useState(false);
  const [activeTab, setActiveTab] = useState<TabKey>("commentary");
  const [sideTab, setSideTab] = useState<"chat" | "ask">("chat");
  const seedBalls = useMatchStore((s) => s.seedBalls);

  useMatchSocket(MATCH_ID);

  const matchQuery = useQuery({
    queryKey: ["match", MATCH_ID],
    queryFn: () => api.getMatch(MATCH_ID),
  });

  const offlineFallback = matchQuery.isError ? loadOfflineSnapshot() : null;
  const match = matchQuery.data || offlineFallback?.match;

  useEffect(() => {
    if (match?.recent_balls?.length) {
      seedBalls(match.recent_balls);
    }
  }, [match?.recent_balls, seedBalls]);

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 dark:bg-navy-950 dark:text-slate-100">
      <Header onOpenAuth={() => setAuthOpen(true)} matchId={MATCH_ID} />

      <main className="mx-auto max-w-7xl space-y-5 px-4 py-5 sm:px-6">
        {matchQuery.isLoading && !match ? (
          <div className="space-y-4" aria-busy="true" aria-label="Loading match centre">
            <div className="h-44 animate-pulse rounded-2xl bg-slate-200 dark:bg-navy-900" />
            <div className="grid gap-5 lg:grid-cols-12">
              <div className="h-96 animate-pulse rounded-2xl bg-slate-200 dark:bg-navy-900 lg:col-span-8" />
              <div className="h-96 animate-pulse rounded-2xl bg-slate-200 dark:bg-navy-900 lg:col-span-4" />
            </div>
          </div>
        ) : !match ? (
          <div className="rounded-2xl border border-rose-500/30 bg-rose-500/10 p-6 text-center text-sm text-rose-400">
            Unable to load match data. Please check backend connectivity and refresh.
          </div>
        ) : (
          <>
            <ScoreHero match={match} isOfflineFallback={Boolean(offlineFallback && !matchQuery.data)} />

            <div className="grid gap-5 lg:grid-cols-12">
              {/* Primary Match Tabs (Commentary, Scorecard, Predictions, Leaderboard, Analytics) */}
              <div className="space-y-4 lg:col-span-8">
                <nav
                  aria-label="Match sections"
                  className="flex gap-1.5 overflow-x-auto rounded-xl border border-slate-200 bg-white p-1.5 dark:border-navy-700/80 dark:bg-navy-900"
                >
                  {TABS.map((tab) => {
                    const Icon = tab.icon;
                    const active = activeTab === tab.key;
                    return (
                      <button
                        key={tab.key}
                        type="button"
                        onClick={() => setActiveTab(tab.key)}
                        aria-current={active ? "page" : undefined}
                        className={`inline-flex shrink-0 items-center gap-1.5 rounded-lg px-3 py-2 text-xs font-semibold transition-colors sm:text-sm ${
                          active
                            ? "bg-electric-500 text-white shadow-sm"
                            : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-navy-800"
                        }`}
                      >
                        <Icon className="h-4 w-4" />
                        <span>{tab.label}</span>
                      </button>
                    );
                  })}
                </nav>

                {activeTab === "commentary" && (
                  <CommentaryFeed
                    recentBallsFallback={match.recent_balls}
                    inningsSummaries={match.innings_summaries}
                  />
                )}
                {activeTab === "scorecard" && (
                  <ScorecardPanel
                    scorecards={match.innings_scorecards}
                    currentInnings={match.current_innings}
                  />
                )}
                {activeTab === "predictions" && (
                  <PredictionsPanel matchId={MATCH_ID} onOpenAuth={() => setAuthOpen(true)} />
                )}
                {activeTab === "leaderboard" && <LeaderboardPanel matchId={MATCH_ID} />}
                {activeTab === "analytics" && (
                  <AnalyticsPanel
                    scorecards={match.innings_scorecards}
                    recentBallsFallback={match.recent_balls}
                    gameCycle={match.game_cycle}
                  />
                )}
              </div>

              {/* Right Column: Moderated Fan Chat + Grounded AI Ask the Match */}
              <aside className="space-y-4 lg:col-span-4">
                <div className="grid grid-cols-2 gap-1.5 rounded-xl border border-slate-200 bg-white p-1.5 dark:border-navy-700/80 dark:bg-navy-900">
                  <button
                    type="button"
                    onClick={() => setSideTab("chat")}
                    className={`inline-flex items-center justify-center gap-1.5 rounded-lg py-2 text-xs font-semibold transition-colors ${
                      sideTab === "chat"
                        ? "bg-electric-500 text-white"
                        : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-navy-800"
                    }`}
                  >
                    <MessageSquare className="h-3.5 w-3.5" />
                    Fan Chat
                  </button>
                  <button
                    type="button"
                    onClick={() => setSideTab("ask")}
                    className={`inline-flex items-center justify-center gap-1.5 rounded-lg py-2 text-xs font-semibold transition-colors ${
                      sideTab === "ask"
                        ? "bg-electric-500 text-white"
                        : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-navy-800"
                    }`}
                  >
                    <Bot className="h-3.5 w-3.5" />
                    Ask AI
                  </button>
                </div>

                {sideTab === "chat" ? (
                  <FanChatPanel matchId={MATCH_ID} onOpenAuth={() => setAuthOpen(true)} />
                ) : (
                  <AskMatchPanel matchId={MATCH_ID} />
                )}
              </aside>
            </div>
          </>
        )}
      </main>

      <AuthModal open={authOpen} onClose={() => setAuthOpen(false)} />
    </div>
  );
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <MatchCentre />
    </QueryClientProvider>
  );
}
