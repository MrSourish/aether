from datetime import datetime
from uuid import UUID

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin, UUIDType


class GuestSession(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "guest_sessions"

    host_user_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    guest_label: Mapped[str] = mapped_column(String(128), default="Guest", nullable=False)
    token_jti: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="active", index=True, nullable=False)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    admin_reviewed_by: Mapped[UUID | None] = mapped_column(UUIDType, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    admin_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class GuestDataRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "guest_data_records"

    guest_session_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("guest_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    data_type: Mapped[str] = mapped_column(String(64), nullable=False)
    content: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    visible_to_guest: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class BiometricCredential(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "biometric_credentials"

    user_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    biometric_type: Mapped[str] = mapped_column(String(32), nullable=False)  # face | fingerprint
    credential_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    device_name: Mapped[str] = mapped_column(String(128), default="default", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class KnowledgeEntry(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "knowledge_entries"

    user_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    domain: Mapped[str] = mapped_column(String(32), nullable=False, index=True)  # personal | professional
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    metadata_json: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    tags: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)


class CrossDomainLink(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "cross_domain_links"

    user_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    source_entry_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("knowledge_entries.id", ondelete="CASCADE"), nullable=False, index=True)
    target_entry_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("knowledge_entries.id", ondelete="CASCADE"), nullable=False, index=True)
    link_type: Mapped[str] = mapped_column(String(64), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class BusinessEntity(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "business_entities"

    user_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    business_type: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    departments: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    metadata_json: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)


class UserIntegration(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "user_integrations"

    user_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    domain: Mapped[str] = mapped_column(String(32), nullable=False, index=True)  # personal | professional
    provider: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    config: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)


class UniversalPlugin(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "universal_plugins"

    name: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    version: Mapped[str] = mapped_column(String(32), default="1.0.0", nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    config: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)


class AIPersona(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "ai_personas"

    user_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    ai_name: Mapped[str] = mapped_column(String(64), default="AETHER", nullable=False)
    voice_style: Mapped[str] = mapped_column(String(64), default="neutral", nullable=False)
    preferences: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)


class SubBot(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "sub_bots"

    user_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    purpose: Mapped[str] = mapped_column(Text, nullable=False)
    allowed_domains: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    allowed_categories: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class ManagedDevice(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "managed_devices"

    user_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    device_name: Mapped[str] = mapped_column(String(128), nullable=False)
    device_type: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="unconnected", nullable=False)
    capabilities: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
