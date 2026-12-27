export interface User {
  id: string;
  email: string;
  name: string;
  role: "fan" | "admin";
  created_at: string;
}

export interface AuthResponse {
  token: string;
  user: User;
}

export interface Team {
  id: string;
  name: string;
  short_name: string;
  flag_emoji: string;
  color_hex: string;
}

export interface BatterStat {
  player_id: string;
  name: string;
  batting_order: number;
  is_captain: boolean;
  is_keeper: boolean;
  runs: number;
  balls: number;
  fours: number;
  sixes: number;
  strike_rate: number;
  did_bat: boolean;
  is_out: boolean;
  dismissal_text: string;
}

export interface BowlerStat {
  player_id: string;
  name: string;
  bowling_style: string;
  overs_display: string;
  legal_balls: number;
  maidens: number;
  runs: number;
  wickets: number;
  economy: number;
}

export interface FallOfWicket {
  wicket_number: number;
  score_runs: number;
  overs_display: string;
  player_id: string;
  player_name: string;
  dismissal_text: string;
}

export interface Partnership {
  batter1_id: string;
  batter1_name: string;
  batter2_id: string;
  batter2_name: string;
  runs: number;
  balls: number;
  wicket_number?: number | null;
}

export interface InningsScorecard {
  innings_number: number;
  batting_team: Team;
  bowling_team: Team;
  total_runs: number;
  wickets: number;
  legal_balls: number;
  overs_display: string;
  crr: number;
  extras_total: number;
  wides: number;
  no_balls: number;
  is_completed: boolean;
  target_runs: number | null;
  batters: BatterStat[];
  bowlers: BowlerStat[];
  fall_of_wickets: FallOfWicket[];
  partnerships: Partnership[];
  overs_runs: Record<string, number>;
}

export interface BallEvent {
  id: string;
  match_id: string;
  game_cycle: number;
  seq: number;
  innings: number;
  over: number;
  ball_in_over: number;
  legal_ball_number: number;
  batter_id: string;
  batter_name: string;
  non_striker_id: string;
  non_striker_name: string;
  bowler_id: string;
  bowler_name: string;
  runs_off_bat: number;
  extras: number;
  extra_type: string | null;
  total_runs: number;
  is_legal: boolean;
  is_four: boolean;
  is_six: boolean;
  is_wicket: boolean;
  wicket_type: string | null;
  dismissed_player_id: string | null;
  dismissed_player_name: string | null;
  score_runs: number;
  score_wickets: number;
  overs_display: string;
  event_label: string;
  commentary: string | null;
  commentary_source: string | null;
  created_at: string;
}

export interface InningsSummary {
  innings_number: number;
  game_cycle: number;
  summary_text: string;
  highlights: string[];
  source: string;
  created_at: string;
}

export interface MatchDetail {
  id: string;
  title: string;
  format: string;
  venue: string;
  status: string;
  game_cycle: number;
  last_seq: number;
  current_innings: number;
  overs_per_innings: number;
  target_runs: number | null;
  result_text: string | null;
  team1: Team;
  team2: Team;
  batting_team: Team | null;
  bowling_team: Team | null;
  score_runs: number;
  score_wickets: number;
  overs_display: string;
  crr: number;
  rrr: number | null;
  remaining_balls: number;
  toss_winner_id: string | null;
  toss_decision: string;
  winner_team_id: string | null;
  current_over_number: number;
  striker: BatterStat | null;
  non_striker: BatterStat | null;
  current_bowler: BowlerStat | null;
  current_partnership: Partnership | null;
  recent_balls: BallEvent[];
  innings_scorecards: InningsScorecard[];
  innings_summaries: InningsSummary[];
}

export type PredictionBucket = "0-5" | "6-10" | "11+";

export interface PredictionItem {
  id: string;
  match_id: string;
  game_cycle: number;
  user_id: string;
  innings: number;
  over: number;
  bucket: PredictionBucket;
  actual_runs: number | null;
  actual_bucket: string | null;
  points_awarded: number;
  is_scored: boolean;
  scored_at: string | null;
  created_at: string;
}

export interface LeaderboardEntry {
  rank: number;
  user_id: string;
  name: string;
  total_points: number;
  total_predictions: number;
  scored_predictions: number;
  correct_predictions: number;
  accuracy_pct: number;
}

export interface UpcomingOverWindow {
  game_cycle: number;
  innings: number;
  over: number;
  is_open: boolean;
  already_predicted: boolean;
  user_bucket: PredictionBucket | null;
}

export interface LeaderboardResponse {
  match_id: string;
  game_cycle: number;
  entries: LeaderboardEntry[];
  current_user: LeaderboardEntry | null;
  upcoming: UpcomingOverWindow | null;
}

export interface MyPredictionsResponse {
  predictions: PredictionItem[];
  upcoming: UpcomingOverWindow | null;
}

export interface ChatMessage {
  id: string;
  match_id: string;
  user_id: string;
  user_name: string;
  text: string;
  created_at: string;
}

export interface AskMatchResponse {
  answer: string;
  intent: string;
  grounded: boolean;
  suggested_questions: string[];
}
