from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import JSON, DateTime
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# Cross-dialect JSON type: uses JSONB on PostgreSQL, standard JSON on SQLite (for tests).
JSONType = JSON().with_variant(JSONB(), "postgresql")
UUIDType = PG_UUID(as_uuid=True)


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""


class UUIDPrimaryKeyMixin:
    """Provides a UUID primary key column."""

    id: Mapped[UUID] = mapped_column(UUIDType, primary_key=True, default=uuid4)


class TimestampMixin:
    """Provides UTC created_at and updated_at lifecycle timestamps."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )
