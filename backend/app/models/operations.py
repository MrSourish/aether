from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin, UUIDType


class WorkItem(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "work_items"
    __table_args__ = (Index("ix_work_items_scope", "user_id", "domain", "status", "due_at"),)

    user_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("users.id", ondelete="CASCADE"))
    domain: Mapped[str] = mapped_column(String(16))
    kind: Mapped[str] = mapped_column(String(16))
    title: Mapped[str] = mapped_column(String(200))
    notes: Mapped[str] = mapped_column(Text, default="")
    contact: Mapped[str] = mapped_column(String(200), default="")
    status: Mapped[str] = mapped_column(String(16), default="open")
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    recurrence_days: Mapped[int | None] = mapped_column(Integer)
    completions: Mapped[int] = mapped_column(Integer, default=0)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class MarketWatch(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "market_watch"
    __table_args__ = (UniqueConstraint("user_id", "symbol", name="uq_market_watch_owner_symbol"),)

    user_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("users.id", ondelete="CASCADE"))
    symbol: Mapped[str] = mapped_column(String(24))
    source: Mapped[str] = mapped_column(String(32), default="none")
    closes: Mapped[list] = mapped_column(JSONType, default=list)
