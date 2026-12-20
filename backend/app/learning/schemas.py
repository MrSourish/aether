from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.learning.enums import HypothesisStatus, LearningDomain, ObservationKind


class ObservationCreateRequest(BaseModel):
    source_type: str = Field(min_length=1, max_length=64)
    source_ref: str | None = Field(default=None, max_length=255)
    domain: LearningDomain
    observation_kind: ObservationKind = ObservationKind.SAID
    content: str = Field(min_length=1)
    context: dict[str, Any] = Field(default_factory=dict)
    classification: str = "explicit"


class ObservationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source_type: str
    source_ref: str | None = None
    domain: str
    observation_kind: str
    content: str
    processing_status: str
    observed_at: datetime


class HypothesisResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    domain: str
    description: str
    proposed_interpretation: str
    alternative_explanations: list[str]
    raw_confidence: float
    calibrated_confidence: float
    status: str
    version: int
    first_observed_at: datetime
    latest_observed_at: datetime


class HypothesisFeedbackRequest(BaseModel):
    status: HypothesisStatus
    corrected_interpretation: str | None = None


class ProfileVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    version_number: int
    confirmed_insights: dict[str, Any]
    active_hypotheses: dict[str, Any]
    summary_notes: str | None = None
    created_at: datetime


class LearningOverviewResponse(BaseModel):
    total_observations: int
    total_signals: int
    active_hypotheses: int
    confirmed_insights: int
    pending_reviews: int
    is_paused: bool
