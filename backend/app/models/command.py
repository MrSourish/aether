from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Index, Integer, LargeBinary, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin, UUIDType


class AssistantExchange(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "assistant_exchanges"
    __table_args__ = (Index("ix_assistant_scope", "user_id", "domain", "bot_id", "created_at"),)

    user_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("users.id", ondelete="CASCADE"))
    domain: Mapped[str] = mapped_column(String(32))
    bot_id: Mapped[UUID | None] = mapped_column(
        UUIDType, ForeignKey("sub_bots.id", ondelete="CASCADE")
    )
    prompt: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text)
    provider: Mapped[str] = mapped_column(String(64))
    model: Mapped[str] = mapped_column(String(192))


class Passkey(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "passkeys"

    user_id: Mapped[UUID] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    credential_id: Mapped[bytes] = mapped_column(LargeBinary, unique=True)
    public_key: Mapped[bytes] = mapped_column(LargeBinary)
    sign_count: Mapped[int] = mapped_column(Integer)


class PasskeyChallenge(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "passkey_challenges"

    user_id: Mapped[UUID | None] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="CASCADE")
    )
    session_jti: Mapped[str | None] = mapped_column(String(64))
    challenge: Mapped[bytes] = mapped_column(LargeBinary)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class SpeakerProfile(Base, TimestampMixin):
    __tablename__ = "speaker_profiles"

    user_id: Mapped[UUID] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True,
    )
    embeddings: Mapped[list | dict] = mapped_column(JSONType)
    wake_phrase: Mapped[str] = mapped_column(String(64), default="Hey Aether")
