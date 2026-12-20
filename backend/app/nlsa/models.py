from uuid import UUID

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin, UUIDType


class SystemConfiguration(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "system_configurations"

    owner_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    key: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    value_json: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    is_secret: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)


class ConfigurationVersion(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "configuration_versions"

    config_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("system_configurations.id", ondelete="CASCADE"), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    previous_value: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    new_value: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    changed_by_action: Mapped[str] = mapped_column(String(64), nullable=False)


class ConfigurationChangeRequest(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "configuration_change_requests"

    owner_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    instruction: Mapped[str] = mapped_column(Text, nullable=False)
    action_id: Mapped[str] = mapped_column(String(64), nullable=False)
    target_key: Mapped[str] = mapped_column(String(128), nullable=False)
    proposed_value: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    risk_level: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending_approval", nullable=False, index=True)
    result_message: Mapped[str | None] = mapped_column(Text, nullable=True)


class DeviceConfiguration(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "device_configurations"

    owner_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    device_name: Mapped[str] = mapped_column(String(128), nullable=False)
    device_type: Mapped[str] = mapped_column(String(64), default="desktop", nullable=False)
    sync_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    config_overrides: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    last_ack_version: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
