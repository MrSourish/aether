from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.memory.enums import (
    MemoryCategory,
    MemoryLinkType,
    MemorySourceType,
    MemoryValidityStatus,
    MemoryVerificationStatus,
)


class MemoryCaptureRequest(BaseModel):
    source_type: MemorySourceType
    source_ref: str | None = Field(default=None, max_length=255)
    raw_content: str = Field(min_length=1)
    category: MemoryCategory | None = None
    importance: float = Field(default=0.6, ge=0.0, le=1.0)
    captured_at: datetime | None = None


class MemoryUpdateRequest(BaseModel):
    content: str | None = Field(default=None, min_length=1)
    category: MemoryCategory | None = None
    importance: float | None = Field(default=None, ge=0.0, le=1.0)
    verification_status: MemoryVerificationStatus | None = None
    validity_status: MemoryValidityStatus | None = None


class MemoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    owner_id: UUID
    category: str
    content: str
    source_id: UUID | None = None
    source_reference: str | None = None
    supporting_evidence: str | None = None
    confidence: float
    importance: float
    recency_score: float
    verification_status: str
    validity_status: str
    last_accessed_at: datetime | None = None
    metadata_json: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class MemoryCaptureResponse(BaseModel):
    source_id: UUID
    stored_count: int
    duplicates_skipped: int
    memories: list[MemoryResponse]


class MemoryLinkCreateRequest(BaseModel):
    target_type: MemoryLinkType
    target_id: str = Field(min_length=1, max_length=128)
    relation_label: str = Field(default="related_to", min_length=1, max_length=64)


class MemoryLinkResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source_memory_id: UUID
    target_type: str
    target_id: str
    relation_label: str
    created_at: datetime


class MemoryRetrieveRequest(BaseModel):
    query: str = Field(min_length=1)
    limit: int = Field(default=5, ge=1, le=50)
    categories: list[MemoryCategory] | None = None
    include_working: bool = True


class RetrievedMemoryItem(BaseModel):
    memory: MemoryResponse
    similarity_score: float
    composite_score: float


class MemoryRetrieveResponse(BaseModel):
    query: str
    total_candidates: int
    results: list[RetrievedMemoryItem]


class ConsolidationReport(BaseModel):
    duplicates_found: int
    related_pairs_found: int
    contradictions_flagged: int
    long_term_promotion_candidates: list[UUID]
