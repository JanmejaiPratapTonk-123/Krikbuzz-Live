from datetime import datetime
from typing import Any, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, new_uuid, utcnow


class Team(Base):
    __tablename__ = "teams"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    short_name: Mapped[str] = mapped_column(String(10), unique=True, nullable=False)
    flag_emoji: Mapped[str] = mapped_column(String(16), default="", nullable=False)
    color_hex: Mapped[str] = mapped_column(String(16), default="#2563EB", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    players: Mapped[list["Player"]] = relationship(back_populates="team")


class Player(Base):
    __tablename__ = "players"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    team_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("teams.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    role: Mapped[str] = mapped_column(String(30), default="batter", nullable=False)
    batting_order: Mapped[int] = mapped_column(Integer, nullable=False)
    batting_style: Mapped[str] = mapped_column(String(40), default="Right-hand bat", nullable=False)
    bowling_style: Mapped[str] = mapped_column(String(40), default="", nullable=False)
    is_captain: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_keeper: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    team: Mapped["Team"] = relationship(back_populates="players")

    __table_args__ = (
        UniqueConstraint("team_id", "batting_order", name="uq_player_team_order"),
    )


class Match(TimestampMixin, Base):
    __tablename__ = "matches"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    format: Mapped[str] = mapped_column(String(20), default="T20", nullable=False)
    venue: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="live", nullable=False)

    team1_id: Mapped[str] = mapped_column(String(36), ForeignKey("teams.id"), nullable=False)
    team2_id: Mapped[str] = mapped_column(String(36), ForeignKey("teams.id"), nullable=False)
    batting_team_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("teams.id"), nullable=True
    )
    bowling_team_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("teams.id"), nullable=True
    )
    toss_winner_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("teams.id"), nullable=True
    )
    toss_decision: Mapped[str] = mapped_column(String(20), default="bat", nullable=False)

    game_cycle: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    last_seq: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    current_innings: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    overs_per_innings: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    target_runs: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    winner_team_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("teams.id"), nullable=True
    )
    result_text: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    state_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class Innings(TimestampMixin, Base):
    __tablename__ = "innings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    match_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("matches.id", ondelete="CASCADE"), nullable=False
    )
    game_cycle: Mapped[int] = mapped_column(Integer, nullable=False)
    innings_number: Mapped[int] = mapped_column(Integer, nullable=False)
    batting_team_id: Mapped[str] = mapped_column(String(36), ForeignKey("teams.id"), nullable=False)
    bowling_team_id: Mapped[str] = mapped_column(String(36), ForeignKey("teams.id"), nullable=False)

    total_runs: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    wickets: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    legal_balls: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    extras_total: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    wides: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    no_balls: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    target_runs: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    __table_args__ = (
        UniqueConstraint("match_id", "game_cycle", "innings_number", name="uq_innings_cycle_num"),
        Index("ix_innings_match_cycle", "match_id", "game_cycle", "innings_number"),
    )


class Ball(Base):
    __tablename__ = "balls"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    match_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("matches.id", ondelete="CASCADE"), nullable=False
    )
    innings_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("innings.id", ondelete="CASCADE"), nullable=False
    )
    game_cycle: Mapped[int] = mapped_column(Integer, nullable=False)
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    innings_number: Mapped[int] = mapped_column(Integer, nullable=False)
    over_number: Mapped[int] = mapped_column(Integer, nullable=False)
    ball_in_over: Mapped[int] = mapped_column(Integer, nullable=False)
    legal_ball_number: Mapped[int] = mapped_column(Integer, nullable=False)

    batter_id: Mapped[str] = mapped_column(String(36), ForeignKey("players.id"), nullable=False)
    non_striker_id: Mapped[str] = mapped_column(String(36), ForeignKey("players.id"), nullable=False)
    bowler_id: Mapped[str] = mapped_column(String(36), ForeignKey("players.id"), nullable=False)

    runs_off_bat: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    extras: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    extra_type: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    total_runs: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    is_legal: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_four: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_six: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_wicket: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    wicket_type: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    dismissed_player_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("players.id"), nullable=True
    )

    score_runs: Mapped[int] = mapped_column(Integer, nullable=False)
    score_wickets: Mapped[int] = mapped_column(Integer, nullable=False)
    overs_display: Mapped[str] = mapped_column(String(16), nullable=False)
    event_label: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    commentary: Mapped[Optional["Commentary"]] = relationship(
        back_populates="ball", uselist=False, lazy="joined"
    )

    __table_args__ = (
        UniqueConstraint("match_id", "seq", name="uq_ball_match_seq"),
        Index("ix_balls_match_seq", "match_id", "seq"),
        Index("ix_balls_match_cycle_innings_over", "match_id", "game_cycle", "innings_number", "over_number"),
    )


class InningsSummary(Base):
    __tablename__ = "innings_summaries"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    match_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("matches.id", ondelete="CASCADE"), nullable=False
    )
    innings_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("innings.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    game_cycle: Mapped[int] = mapped_column(Integer, nullable=False)
    innings_number: Mapped[int] = mapped_column(Integer, nullable=False)
    summary_text: Mapped[str] = mapped_column(Text, nullable=False)
    highlights_json: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    source: Mapped[str] = mapped_column(String(30), default="template", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    __table_args__ = (
        UniqueConstraint(
            "match_id", "game_cycle", "innings_number", name="uq_summary_match_cycle_innings"
        ),
    )
