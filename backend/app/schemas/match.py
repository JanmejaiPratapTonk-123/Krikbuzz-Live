from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class TeamOut(BaseModel):
    id: str
    name: str
    short_name: str
    flag_emoji: str
    color_hex: str

    model_config = {"from_attributes": True}


class BatterStatOut(BaseModel):
    player_id: str
    name: str
    batting_order: int
    is_captain: bool = False
    is_keeper: bool = False
    runs: int
    balls: int
    fours: int
    sixes: int
    strike_rate: float
    did_bat: bool
    is_out: bool
    dismissal_text: str


class BowlerStatOut(BaseModel):
    player_id: str
    name: str
    bowling_style: str = ""
    overs_display: str
    legal_balls: int
    maidens: int
    runs: int
    wickets: int
    economy: float


class FallOfWicketOut(BaseModel):
    wicket_number: int
    score_runs: int
    overs_display: str
    player_id: str
    player_name: str
    dismissal_text: str


class PartnershipOut(BaseModel):
    batter1_id: str
    batter1_name: str
    batter2_id: str
    batter2_name: str
    runs: int
    balls: int
    wicket_number: Optional[int] = None


class InningsScorecardOut(BaseModel):
    innings_number: int
    batting_team: TeamOut
    bowling_team: TeamOut
    total_runs: int
    wickets: int
    legal_balls: int
    overs_display: str
    crr: float
    extras_total: int
    wides: int
    no_balls: int
    is_completed: bool
    target_runs: Optional[int] = None
    batters: List[BatterStatOut]
    bowlers: List[BowlerStatOut]
    fall_of_wickets: List[FallOfWicketOut]
    partnerships: List[PartnershipOut]
    overs_runs: Dict[str, int]


class BallOut(BaseModel):
    id: str
    match_id: str
    game_cycle: int
    seq: int
    innings: int
    over: int
    ball_in_over: int
    legal_ball_number: int
    batter_id: str
    batter_name: str
    non_striker_id: str
    non_striker_name: str
    bowler_id: str
    bowler_name: str
    runs_off_bat: int
    extras: int
    extra_type: Optional[str] = None
    total_runs: int
    is_legal: bool
    is_four: bool
    is_six: bool
    is_wicket: bool
    wicket_type: Optional[str] = None
    dismissed_player_id: Optional[str] = None
    dismissed_player_name: Optional[str] = None
    score_runs: int
    score_wickets: int
    overs_display: str
    event_label: str
    commentary: Optional[str] = None
    commentary_source: Optional[str] = None
    created_at: datetime


class BallsResponse(BaseModel):
    balls: List[BallOut]


class InningsSummaryOut(BaseModel):
    innings_number: int
    game_cycle: int
    summary_text: str
    highlights: List[str]
    source: str
    created_at: datetime


class MatchSummaryOut(BaseModel):
    id: str
    title: str
    format: str
    venue: str
    status: str
    game_cycle: int
    last_seq: int
    current_innings: int
    overs_per_innings: int
    target_runs: Optional[int] = None
    result_text: Optional[str] = None
    team1: TeamOut
    team2: TeamOut
    batting_team: Optional[TeamOut] = None
    bowling_team: Optional[TeamOut] = None
    score_runs: int = 0
    score_wickets: int = 0
    overs_display: str = "0.0"
    crr: float = 0.0
    rrr: Optional[float] = None
    remaining_balls: int = 120


class MatchListResponse(BaseModel):
    matches: List[MatchSummaryOut]


class MatchDetailOut(MatchSummaryOut):
    toss_winner_id: Optional[str] = None
    toss_decision: str
    winner_team_id: Optional[str] = None
    current_over_number: int = 1
    striker: Optional[BatterStatOut] = None
    non_striker: Optional[BatterStatOut] = None
    current_bowler: Optional[BowlerStatOut] = None
    current_partnership: Optional[PartnershipOut] = None
    recent_balls: List[BallOut] = Field(default_factory=list)
    innings_scorecards: List[InningsScorecardOut] = Field(default_factory=list)
    innings_summaries: List[InningsSummaryOut] = Field(default_factory=list)


class SimulateRequest(BaseModel):
    steps: int = Field(default=1, ge=1, le=20)
