from uuid import UUID

from sqlalchemy import Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin, UUIDType


class PredictionRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "prediction_records"

    owner_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    prediction_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    predicted_outcome: Mapped[str] = mapped_column(Text, nullable=False)
    probability: Mapped[float | None] = mapped_column(Float, nullable=True)
    confidence_level: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    evidence_refs: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    assumptions: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    forecast_horizon: Mapped[str] = mapped_column(String(64), default="30d", nullable=False)
    actual_outcome: Mapped[str | None] = mapped_column(Text, nullable=True)
    evaluation_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    method_version: Mapped[str] = mapped_column(String(64), default="cpu_stat_v1", nullable=False)


class AnticipatedNeed(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "anticipated_needs"

    owner_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    project_name: Mapped[str] = mapped_column(String(255), nullable=False)
    need_title: Mapped[str] = mapped_column(String(255), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    expected_period: Mapped[str] = mapped_column(String(64), default="upcoming", nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.7, nullable=False)
    dependencies: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
