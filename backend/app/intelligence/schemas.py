from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.intelligence.enums import (
    ClassificationType,
    ContradictionStatus,
    IntelligenceCategory,
    ValidityStatus,
    VerificationStatus,
)


class IntelligenceCreateRequest(BaseModel):
    category: IntelligenceCategory
    subcategory: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=1, max_length=255)
    description: str = Field(min_length=1)
    supporting_evidence: str | None = None
    confidence_score: float = Field(default=0.8, ge=0.0, le=1.0)
    classification: ClassificationType = ClassificationType.EXPLICIT
    observed_at: datetime | None = None
    attributes: dict[str, Any] = Field(default_factory=dict)


class IntelligenceUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, min_length=1)
    subcategory: str | None = Field(default=None, min_length=1, max_length=64)
    confidence_score: float | None = Field(default=None, ge=0.0, le=1.0)
    validity_status: ValidityStatus | None = None
    attributes: dict[str, Any] | None = None
    reason: str | None = None


class IntelligenceVerifyRequest(BaseModel):
    verification_status: VerificationStatus
    reason: str | None = None


class IntelligenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    owner_id: UUID
    category: str
    subcategory: str
    title: str
    description: str
    source_id: UUID | None = None
    supporting_evidence: str | None = None
    confidence_score: float
    classification: str
    verification_status: str
    validity_status: str
    observed_at: datetime
    attributes: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class IntelligenceHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    record_id: UUID
    actor_id: UUID | None = None
    change_type: str
    previous_state: dict[str, Any]
    new_state: dict[str, Any]
    reason: str | None = None
    created_at: datetime


class ContradictionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    existing_record_id: UUID
    conflicting_record_id: UUID
    status: str
    conflict_summary: str
    suggested_interpretation: str | None = None
    resolution_notes: str | None = None
    resolved_at: datetime | None = None
    created_at: datetime


class ContradictionResolveRequest(BaseModel):
    status: ContradictionStatus
    resolution_notes: str | None = None


class ExtractionRequest(BaseModel):
    source_type: str = Field(min_length=1, max_length=64)
    source_ref: str | None = Field(default=None, max_length=255)
    raw_content: str = Field(min_length=1)
    observed_at: datetime | None = None


class ExtractionResponse(BaseModel):
    source_id: UUID
    extracted_count: int
    duplicates_skipped: int
    contradictions_detected: int
    records: list[IntelligenceResponse]


class AnalyticsSummaryResponse(BaseModel):
    total_records: int
    by_category: dict[str, int]
    by_verification_status: dict[str, int]
    active_goals_count: int
    open_contradictions_count: int
    professional_vs_personal_interests: dict[str, int]
