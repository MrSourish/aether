from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin, UUIDType


class LearningObservation(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "learning_observations"

    owner_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    source_type: Mapped[str] = mapped_column(String(64), nullable=False)
    source_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)
    domain: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    observation_kind: Mapped[str] = mapped_column(String(32), default="said", nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    context: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    classification: Mapped[str] = mapped_column(String(32), default="explicit", nullable=False)
    processing_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False)


class LearningSignal(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "learning_signals"

    owner_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    observation_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("learning_observations.id", ondelete="CASCADE"), nullable=False, index=True)
    domain: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    attribute: Mapped[str] = mapped_column(String(128), nullable=False)
    extracted_value: Mapped[str] = mapped_column(Text, nullable=False)
    supporting_evidence: Mapped[str] = mapped_column(Text, nullable=False)
    classification: Mapped[str] = mapped_column(String(32), default="inferred", nullable=False)
    raw_confidence: Mapped[float] = mapped_column(Float, default=0.6, nullable=False)
    extraction_model: Mapped[str] = mapped_column(String(64), default="cpu_baseline", nullable=False)
    validation_status: Mapped[str] = mapped_column(String(32), default="valid", nullable=False)


class LearningHypothesis(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "learning_hypotheses"

    owner_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    domain: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    proposed_interpretation: Mapped[str] = mapped_column(Text, nullable=False)
    alternative_explanations: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    raw_confidence: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    calibrated_confidence: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="awaiting_owner_review", nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    first_observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False)
    latest_observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False)


class HypothesisEvidence(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "hypothesis_evidence"

    hypothesis_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("learning_hypotheses.id", ondelete="CASCADE"), nullable=False, index=True)
    observation_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("learning_observations.id", ondelete="CASCADE"), nullable=False)
    stance: Mapped[str] = mapped_column(String(16), default="supporting", nullable=False)  # supporting | contradicting
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class ProfileVersion(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "profile_versions"

    owner_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    confirmed_insights: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    active_hypotheses: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    summary_notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class LearningConfig(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "learning_configs"

    owner_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    is_paused: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    enabled_domains: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    disabled_sources: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
