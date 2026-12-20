from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import DateTime, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin, UUIDType


class MemorySource(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Original captured source material kept separate from extracted memories."""

    __tablename__ = "memory_sources"

    owner_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    source_type: Mapped[str] = mapped_column(String(64), nullable=False)
    source_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)
    raw_content: Mapped[str] = mapped_column(Text, nullable=False)
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False)
    metadata_json: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)


class MemoryItem(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Permanent or working memory unit with provenance, confidence, and embedding."""

    __tablename__ = "memory_items"

    owner_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)

    source_id: Mapped[UUID | None] = mapped_column(UUIDType, ForeignKey("memory_sources.id", ondelete="SET NULL"), nullable=True)
    source_reference: Mapped[str | None] = mapped_column(String(255), nullable=True)
    supporting_evidence: Mapped[str | None] = mapped_column(Text, nullable=True)

    confidence: Mapped[float] = mapped_column(Float, default=0.7, nullable=False)
    importance: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    recency_score: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)

    verification_status: Mapped[str] = mapped_column(String(32), default="inferred", nullable=False, index=True)
    validity_status: Mapped[str] = mapped_column(String(32), default="active", nullable=False, index=True)

    last_accessed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    embedding: Mapped[list[float] | None] = mapped_column(JSONType, nullable=True)
    metadata_json: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)


class MemoryLink(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Relationship graph edge linking memories to other memories or domain entities."""

    __tablename__ = "memory_links"

    owner_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    source_memory_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("memory_items.id", ondelete="CASCADE"), nullable=False, index=True)
    target_type: Mapped[str] = mapped_column(String(64), nullable=False)
    target_id: Mapped[str] = mapped_column(String(128), nullable=False)
    relation_label: Mapped[str] = mapped_column(String(64), default="related_to", nullable=False)
