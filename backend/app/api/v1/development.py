from base64 import b64encode
from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import Any
from uuid import UUID
from zipfile import ZIP_DEFLATED, ZipFile

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_role
from app.core.config import settings
from app.core.exceptions import AetherError
from app.database.session import get_db
from app.development.models import DevelopmentJob, FeatureProposal
from app.development.service import SelfDevelopmentService
from app.models.entities import User
from app.schemas.common import APIResponse, ResponseMeta

router = APIRouter(prefix="/development", tags=["self-development"])


class ProposalCreateRequest(BaseModel):
    feature_name: str = Field(min_length=1, max_length=255)
    problem_statement: str = Field(min_length=1)
    purpose: str = Field(min_length=1)
    expected_benefits: str = Field(min_length=1)
    implementation_plan: str = Field(min_length=1)
    files_likely_to_change: list[str] = Field(default_factory=list)
    database_impact: str = "None"
    api_impact: str = "None"
    security_impact: str = "Low"
    dependencies: list[str] = Field(default_factory=list)
    test_plan: str = Field(min_length=1)
    risk_assessment: str = Field(min_length=1)
    rollback_plan: str = Field(min_length=1)


class ProposalDecisionRequest(BaseModel):
    notes: str | None = None


class ProposalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    feature_name: str
    problem_statement: str
    purpose: str
    expected_benefits: str
    implementation_plan: str
    test_plan: str
    risk_assessment: str
    rollback_plan: str
    status: str
    decision_notes: str | None = None
    created_at: datetime


class DevelopmentJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    proposal_id: UUID
    branch_name: str
    status: str
    test_results: dict[str, Any]
    review_report: dict[str, Any]
    created_at: datetime


@router.post("/proposals", response_model=APIResponse[ProposalResponse], status_code=201)
async def create_proposal(
    payload: ProposalCreateRequest,
    request: Request,
    user: User = Depends(require_role("owner", "admin")),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[ProposalResponse]:
    service = SelfDevelopmentService(db)
    ip = request.client.host if request.client else None
    proposal = await service.create_proposal(user.id, payload.model_dump(), ip_address=ip)
    return APIResponse(
        data=ProposalResponse.model_validate(proposal),
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/proposals", response_model=APIResponse[list[ProposalResponse]])
async def list_proposals(
    request: Request,
    user: User = Depends(require_role("owner", "admin")),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[list[ProposalResponse]]:
    res = await db.execute(
        select(FeatureProposal)
        .where(FeatureProposal.owner_id == user.id)
        .order_by(FeatureProposal.created_at.desc())
    )
    return APIResponse(
        data=[ProposalResponse.model_validate(p) for p in res.scalars().all()],
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/proposals/{proposal_id}/approve", response_model=APIResponse[ProposalResponse])
async def approve_proposal(
    proposal_id: UUID,
    payload: ProposalDecisionRequest,
    request: Request,
    user: User = Depends(require_role("owner", "admin")),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[ProposalResponse]:
    service = SelfDevelopmentService(db)
    ip = request.client.host if request.client else None
    proposal = await service.decide_proposal(user.id, proposal_id, approve=True, notes=payload.notes, ip_address=ip)
    return APIResponse(
        data=ProposalResponse.model_validate(proposal),
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/proposals/{proposal_id}/reject", response_model=APIResponse[ProposalResponse])
async def reject_proposal(
    proposal_id: UUID,
    payload: ProposalDecisionRequest,
    request: Request,
    user: User = Depends(require_role("owner", "admin")),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[ProposalResponse]:
    service = SelfDevelopmentService(db)
    ip = request.client.host if request.client else None
    proposal = await service.decide_proposal(user.id, proposal_id, approve=False, notes=payload.notes, ip_address=ip)
    return APIResponse(
        data=ProposalResponse.model_validate(proposal),
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/proposals/{proposal_id}/execute", response_model=APIResponse[DevelopmentJobResponse])
async def execute_proposal(
    proposal_id: UUID,
    request: Request,
    user: User = Depends(require_role("owner", "admin")),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[DevelopmentJobResponse]:
    service = SelfDevelopmentService(db)
    ip = request.client.host if request.client else None
    job = await service.execute_in_sandbox(user.id, proposal_id, ip_address=ip)
    return APIResponse(
        data=DevelopmentJobResponse.model_validate(job),
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/proposals/{proposal_id}/scaffold", response_model=APIResponse[dict])
async def download_scaffold(
    proposal_id: UUID,
    user: User = Depends(require_role("owner", "admin")),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[dict]:
    job = await db.scalar(
        select(DevelopmentJob).join(FeatureProposal).where(
            FeatureProposal.id == proposal_id, FeatureProposal.owner_id == user.id,
            DevelopmentJob.status == "ready_for_review",
        ).order_by(DevelopmentJob.created_at.desc()).limit(1)
    )
    if job is None:
        raise AetherError("SCAFFOLD_NOT_FOUND", "A passing scaffold is unavailable for this proposal.", 404)
    root = (Path(settings.AETHER_STORAGE_PATH) / "sandboxes").resolve()
    workspace = Path(job.workspace_path).resolve()
    if not workspace.is_relative_to(root) or workspace == root:
        raise AetherError("SCAFFOLD_NOT_FOUND", "The scaffold files are unavailable.", 404)
    buffer = BytesIO()
    try:
        with ZipFile(buffer, "w", ZIP_DEFLATED) as archive:
            for name in ("feature.py", "test_feature.py"):
                path = (workspace / name).resolve()
                if path.parent != workspace or path.stat().st_size > 40000:
                    raise OSError("Unexpected scaffold file")
                archive.writestr(name, path.read_bytes())
    except OSError as error:
        raise AetherError("SCAFFOLD_NOT_FOUND", "The scaffold files are unavailable.", 404) from error
    return APIResponse(data={"base64": b64encode(buffer.getbuffer()).decode("ascii")})


@router.get("/jobs/{job_id}", response_model=APIResponse[DevelopmentJobResponse])
async def get_development_job(
    job_id: UUID,
    request: Request,
    user: User = Depends(require_role("owner", "admin")),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[DevelopmentJobResponse]:
    res = await db.execute(
        select(DevelopmentJob).join(FeatureProposal).where(
            DevelopmentJob.id == job_id, FeatureProposal.owner_id == user.id,
        )
    )
    job = res.scalar_one_or_none()
    if not job:
        raise AetherError("JOB_NOT_FOUND", "Development job not found", status_code=404)
    return APIResponse(
        data=DevelopmentJobResponse.model_validate(job),
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )
