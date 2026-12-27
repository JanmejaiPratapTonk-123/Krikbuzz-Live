"""Initial database schema for Krikbuzz Live.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-27 00:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False, server_default="fan"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "teams",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("short_name", sa.String(length=10), nullable=False),
        sa.Column("flag_emoji", sa.String(length=16), nullable=False),
        sa.Column("color_hex", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("short_name"),
    )

    op.create_table(
        "players",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("team_id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("role", sa.String(length=30), nullable=False),
        sa.Column("batting_order", sa.Integer(), nullable=False),
        sa.Column("batting_style", sa.String(length=40), nullable=False),
        sa.Column("bowling_style", sa.String(length=40), nullable=False),
        sa.Column("is_captain", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_keeper", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["team_id"], ["teams.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("team_id", "batting_order", name="uq_player_team_order"),
    )
    op.create_index("ix_players_team_id", "players", ["team_id"])

    op.create_table(
        "matches",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("format", sa.String(length=20), nullable=False),
        sa.Column("venue", sa.String(length=200), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("team1_id", sa.String(length=36), nullable=False),
        sa.Column("team2_id", sa.String(length=36), nullable=False),
        sa.Column("batting_team_id", sa.String(length=36), nullable=True),
        sa.Column("bowling_team_id", sa.String(length=36), nullable=True),
        sa.Column("toss_winner_id", sa.String(length=36), nullable=True),
        sa.Column("toss_decision", sa.String(length=20), nullable=False),
        sa.Column("game_cycle", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("last_seq", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("current_innings", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("overs_per_innings", sa.Integer(), nullable=False, server_default="20"),
        sa.Column("target_runs", sa.Integer(), nullable=True),
        sa.Column("winner_team_id", sa.String(length=36), nullable=True),
        sa.Column("result_text", sa.String(length=255), nullable=True),
        sa.Column("state_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["batting_team_id"], ["teams.id"]),
        sa.ForeignKeyConstraint(["bowling_team_id"], ["teams.id"]),
        sa.ForeignKeyConstraint(["team1_id"], ["teams.id"]),
        sa.ForeignKeyConstraint(["team2_id"], ["teams.id"]),
        sa.ForeignKeyConstraint(["toss_winner_id"], ["teams.id"]),
        sa.ForeignKeyConstraint(["winner_team_id"], ["teams.id"]),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "innings",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("match_id", sa.String(length=64), nullable=False),
        sa.Column("game_cycle", sa.Integer(), nullable=False),
        sa.Column("innings_number", sa.Integer(), nullable=False),
        sa.Column("batting_team_id", sa.String(length=36), nullable=False),
        sa.Column("bowling_team_id", sa.String(length=36), nullable=False),
        sa.Column("total_runs", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("wickets", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("legal_balls", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("extras_total", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("wides", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("no_balls", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_completed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("target_runs", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["batting_team_id"], ["teams.id"]),
        sa.ForeignKeyConstraint(["bowling_team_id"], ["teams.id"]),
        sa.ForeignKeyConstraint(["match_id"], ["matches.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("match_id", "game_cycle", "innings_number", name="uq_innings_cycle_num"),
    )
    op.create_index("ix_innings_match_cycle", "innings", ["match_id", "game_cycle", "innings_number"])

    op.create_table(
        "balls",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("match_id", sa.String(length=64), nullable=False),
        sa.Column("innings_id", sa.String(length=36), nullable=False),
        sa.Column("game_cycle", sa.Integer(), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("innings_number", sa.Integer(), nullable=False),
        sa.Column("over_number", sa.Integer(), nullable=False),
        sa.Column("ball_in_over", sa.Integer(), nullable=False),
        sa.Column("legal_ball_number", sa.Integer(), nullable=False),
        sa.Column("batter_id", sa.String(length=36), nullable=False),
        sa.Column("non_striker_id", sa.String(length=36), nullable=False),
        sa.Column("bowler_id", sa.String(length=36), nullable=False),
        sa.Column("runs_off_bat", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("extras", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("extra_type", sa.String(length=20), nullable=True),
        sa.Column("total_runs", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_legal", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("is_four", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_six", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_wicket", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("wicket_type", sa.String(length=30), nullable=True),
        sa.Column("dismissed_player_id", sa.String(length=36), nullable=True),
        sa.Column("score_runs", sa.Integer(), nullable=False),
        sa.Column("score_wickets", sa.Integer(), nullable=False),
        sa.Column("overs_display", sa.String(length=16), nullable=False),
        sa.Column("event_label", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["batter_id"], ["players.id"]),
        sa.ForeignKeyConstraint(["bowler_id"], ["players.id"]),
        sa.ForeignKeyConstraint(["dismissed_player_id"], ["players.id"]),
        sa.ForeignKeyConstraint(["innings_id"], ["innings.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["match_id"], ["matches.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["non_striker_id"], ["players.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("match_id", "seq", name="uq_ball_match_seq"),
    )
    op.create_index("ix_balls_match_seq", "balls", ["match_id", "seq"])
    op.create_index(
        "ix_balls_match_cycle_innings_over",
        "balls",
        ["match_id", "game_cycle", "innings_number", "over_number"],
    )

    op.create_table(
        "commentaries",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("match_id", sa.String(length=64), nullable=False),
        sa.Column("ball_id", sa.String(length=36), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("game_cycle", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("source", sa.String(length=30), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["ball_id"], ["balls.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["match_id"], ["matches.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("ball_id"),
        sa.UniqueConstraint("match_id", "seq", name="uq_commentary_match_seq"),
    )

    op.create_table(
        "innings_summaries",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("match_id", sa.String(length=64), nullable=False),
        sa.Column("innings_id", sa.String(length=36), nullable=False),
        sa.Column("game_cycle", sa.Integer(), nullable=False),
        sa.Column("innings_number", sa.Integer(), nullable=False),
        sa.Column("summary_text", sa.Text(), nullable=False),
        sa.Column("highlights_json", sa.JSON(), nullable=False),
        sa.Column("source", sa.String(length=30), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["innings_id"], ["innings.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["match_id"], ["matches.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("innings_id"),
        sa.UniqueConstraint("match_id", "game_cycle", "innings_number", name="uq_summary_match_cycle_innings"),
    )

    op.create_table(
        "predictions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("match_id", sa.String(length=64), nullable=False),
        sa.Column("game_cycle", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("innings_number", sa.Integer(), nullable=False),
        sa.Column("over_number", sa.Integer(), nullable=False),
        sa.Column("bucket", sa.String(length=10), nullable=False),
        sa.Column("actual_runs", sa.Integer(), nullable=True),
        sa.Column("actual_bucket", sa.String(length=10), nullable=True),
        sa.Column("points_awarded", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_scored", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("scored_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["match_id"], ["matches.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "match_id",
            "game_cycle",
            "user_id",
            "innings_number",
            "over_number",
            name="uq_prediction_cycle_user_over",
        ),
    )
    op.create_index(
        "ix_predictions_over_lookup",
        "predictions",
        ["match_id", "game_cycle", "innings_number", "over_number", "is_scored"],
    )
    op.create_index("ix_predictions_match_user", "predictions", ["match_id", "user_id"])

    op.create_table(
        "chat_messages",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("match_id", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("user_name", sa.String(length=100), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("moderation_status", sa.String(length=20), nullable=False),
        sa.Column("moderation_reason", sa.String(length=200), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["match_id"], ["matches.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_chat_match_created", "chat_messages", ["match_id", "created_at"])

    op.create_table(
        "push_subscriptions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=True),
        sa.Column("match_id", sa.String(length=64), nullable=False),
        sa.Column("endpoint", sa.Text(), nullable=False),
        sa.Column("p256dh", sa.String(length=255), nullable=False),
        sa.Column("auth", sa.String(length=255), nullable=False),
        sa.Column("notify_wickets", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("notify_innings", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("endpoint"),
    )


def downgrade() -> None:
    op.drop_table("push_subscriptions")
    op.drop_index("ix_chat_match_created", table_name="chat_messages")
    op.drop_table("chat_messages")
    op.drop_index("ix_predictions_match_user", table_name="predictions")
    op.drop_index("ix_predictions_over_lookup", table_name="predictions")
    op.drop_table("predictions")
    op.drop_table("innings_summaries")
    op.drop_table("commentaries")
    op.drop_index("ix_balls_match_cycle_innings_over", table_name="balls")
    op.drop_index("ix_balls_match_seq", table_name="balls")
    op.drop_table("balls")
    op.drop_index("ix_innings_match_cycle", table_name="innings")
    op.drop_table("innings")
    op.drop_table("matches")
    op.drop_index("ix_players_team_id", table_name="players")
    op.drop_table("players")
    op.drop_table("teams")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
