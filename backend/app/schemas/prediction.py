from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

PredictionBucket = Literal["0-5", "6-10", "11+"]


class CreatePredictionRequest(BaseModel):
    innings: int = Field(..., ge=1, le=2)
    over: int = Field(..., ge=1, le=20)
    bucket: PredictionBucket


class PredictionOut(BaseModel):
    id: str
    match_id: str
    game_cycle: int
    user_id: str
    innings: int
    over: int
    bucket: str
    actual_runs: Optional[int] = None
    actual_bucket: Optional[str] = None
    points_awarded: int
    is_scored: bool
    scored_at: Optional[datetime] = None
    created_at: datetime


class LeaderboardEntryOut(BaseModel):
    rank: int
    user_id: str
    name: str
    total_points: int
    total_predictions: int
    scored_predictions: int
    correct_predictions: int
    accuracy_pct: float


class UpcomingOverWindowOut(BaseModel):
    game_cycle: int
    innings: int
    over: int
    is_open: bool
    already_predicted: bool = False
    user_bucket: Optional[str] = None


class LeaderboardResponse(BaseModel):
    match_id: str
    game_cycle: int
    entries: List[LeaderboardEntryOut]
    current_user: Optional[LeaderboardEntryOut] = None
    upcoming: Optional[UpcomingOverWindowOut] = None


class MyPredictionsResponse(BaseModel):
    predictions: List[PredictionOut]
    upcoming: Optional[UpcomingOverWindowOut] = None
