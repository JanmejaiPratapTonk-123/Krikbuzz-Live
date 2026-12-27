from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, new_uuid, utcnow


class Commentary(Base):
    __tablename__ = "commentaries"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    match_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("matches.id", ondelete="CASCADE"), nullable=False
    )
    ball_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("balls.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    game_cycle: Mapped[int] = mapped_column(Integer, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(String(30), default="template", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    ball = relationship("Ball", back_populates="commentary")

    __table_args__ = (
        UniqueConstraint("match_id", "seq", name="uq_commentary_match_seq"),
    )
