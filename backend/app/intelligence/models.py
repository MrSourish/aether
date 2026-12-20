from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import DateTime, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin, UUIDType


class EvidenceSource(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Original raw source material kept separate from AI interpretations."""

    __tablename__ = "evidence_sources"

    owner_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    source_type: Mapped[str] = mapped_column(String(64), nullable=False)
    source_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)
    raw_content: Mapped[str] = mapped_column(Text, nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False)
    metadata_json: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)


class IntelligenceRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Structured personal intelligence record across the 9 core categories."""

    __tablename__ = "intelligence_records"

    owner_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    subcategory: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)

    source_id: Mapped[UUID | None] = mapped_column(UUIDType, ForeignKey("evidence_sources.id", ondelete="SET NULL"), nullable=True)
    supporting_evidence: Mapped[str | None] = mapped_column(Text, nullable=True)

    confidence_score: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    classification: Mapped[str] = mapped_column(String(32), default="inferred", nullable=False)
    verification_status: Mapped[str] = mapped_column(String(32), default="pending_verification", nullable=False, index=True)
    validity_status: Mapped[str] = mapped_column(String(32), default="current", nullable=False, index=True)

    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False)
    attributes: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)


class IntelligenceHistory(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable audit/evolution history for intelligence records."""

    __tablename__ = "intelligence_history"

    record_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("intelligence_records.id", ondelete="CASCADE"), nullable=False, index=True)
    actor_id: Mapped[UUID | None] = mapped_column(UUIDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    change_type: Mapped[str] = mapped_column(String(64), nullable=False)
    previous_state: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    new_state: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)


class IntelligenceContradiction(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Tracks detected conflicts between existing and newly extracted intelligence."""

    __tablename__ = "intelligence_contradictions"

    owner_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    existing_record_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("intelligence_records.id", ondelete="CASCADE"), nullable=False)
    conflicting_record_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("intelligence_records.id", ondelete="CASCADE"), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="open", nullable=False, index=True)
    conflict_summary: Mapped[str] = mapped_column(Text, nullable=False)
    suggested_interpretation: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
