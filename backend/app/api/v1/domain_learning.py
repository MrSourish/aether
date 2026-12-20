from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.database.session import get_db
from app.domain_learning.models import KnowledgeConcept, KnowledgeDomain, KnowledgeGap
from app.domain_learning.service import ADLEService
from app.models.entities import User
from app.schemas.common import APIResponse, ResponseMeta

router = APIRouter(prefix="/domains", tags=["adle-domain-learning"])


class DomainCreateRequest(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)]
    description: str = Field(default="", max_length=4000)


class ConceptCreateRequest(BaseModel):
    topic: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)]
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
    explanation: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=6000)]
    source_reference: str | None = Field(default=None, max_length=255)
    retrieved_at: AwareDatetime | None = None


class DomainResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    name: str
    stage: str
    query_count: int
    is_active: bool


class ConceptResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    domain_id: UUID
    topic: str
    title: str
    explanation: str
    source_reference: str | None = None
    is_outdated: bool


@router.post("", response_model=APIResponse[DomainResponse], status_code=201)
async def create_or_record_domain(
    payload: DomainCreateRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[DomainResponse]:
    domain = await ADLEService(db).create_or_record_domain(user.id, payload.name, payload.description)
    return APIResponse(
        data=DomainResponse.model_validate(domain),
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.get("", response_model=APIResponse[list[DomainResponse]])
async def list_domains(
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[list[DomainResponse]]:
    res = await db.execute(select(KnowledgeDomain).where(KnowledgeDomain.owner_id == user.id))
    return APIResponse(
        data=[DomainResponse.model_validate(d) for d in res.scalars().all()],
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/{domain_id}/gaps", response_model=APIResponse[list[dict]])
async def detect_domain_gaps(
    domain_id: UUID,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[list[dict]]:
    gaps = await ADLEService(db).detect_gaps(user.id, domain_id)
    return APIResponse(
        data=[{"id": str(g.id), "missing_concept": g.missing_concept, "status": g.status} for g in gaps],
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/{domain_id}/concepts", response_model=APIResponse[ConceptResponse], status_code=201)
async def add_domain_concept(
    domain_id: UUID,
    payload: ConceptCreateRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[ConceptResponse]:
    concept = await ADLEService(db).add_concept(
        owner_id=user.id,
        domain_id=domain_id,
        topic=payload.topic,
        title=payload.title,
        explanation=payload.explanation,
        source_reference=payload.source_reference,
        retrieved_at=payload.retrieved_at,
    )
    return APIResponse(
        data=ConceptResponse.model_validate(concept),
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/{domain_id}/concepts", response_model=APIResponse[list[ConceptResponse]])
async def list_domain_concepts(
    domain_id: UUID,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[list[ConceptResponse]]:
    res = await db.execute(
        select(KnowledgeConcept).where(
            KnowledgeConcept.domain_id == domain_id,
            KnowledgeConcept.owner_id == user.id,
        )
    )
    return APIResponse(
        data=[ConceptResponse.model_validate(c) for c in res.scalars().all()],
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/{domain_id}/freshness", response_model=APIResponse[dict])
async def check_domain_freshness(
    domain_id: UUID,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[dict]:
    flagged = await ADLEService(db).check_freshness(user.id, domain_id)
    return APIResponse(
        data={"flagged_outdated": flagged},
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )
