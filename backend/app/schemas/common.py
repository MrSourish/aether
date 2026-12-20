from typing import Any, Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class ResponseMeta(BaseModel):
    request_id: str | None = None


class APIResponse(BaseModel, Generic[T]):
    status: str = "ok"
    data: T
    meta: ResponseMeta = ResponseMeta()


class HealthData(BaseModel):
    service: str
    version: str
    environment: str
    database: str


class PublicConfigData(BaseModel):
    app_name: str
    version: str
    environment: str
    default_ai_provider: str
    rate_limit_per_minute: int


class SystemStatusData(BaseModel):
    service: str
    database_connected: bool
    ai_provider: str
    storage_path: str
