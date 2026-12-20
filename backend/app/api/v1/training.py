from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.exceptions import AetherError
from app.database.session import get_db
from app.models.entities import ExportJob, User
from app.schemas.common import APIResponse, ResponseMeta
from app.training.exporter import KnowledgeTransferExporter

router = APIRouter(prefix="/training", tags=["training-export"])


class CreateExportRequest(BaseModel):
    min_confidence: float = Field(default=0.6, ge=0.0, le=1.0)
    version_label: str | None = Field(default=None, max_length=64)


class ExportJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    export_format: str
    status: str
    artifact_path: str | None = None
    metadata_json: dict[str, Any]
    completed_at: datetime | None = None
    created_at: datetime


@router.post("/exports", response_model=APIResponse[ExportJobResponse], status_code=201)
async def create_export(
    payload: CreateExportRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[ExportJobResponse]:
    exporter = KnowledgeTransferExporter(db)
    ip = request.client.host if request.client else None
    job = await exporter.create_export(
        owner_id=user.id,
        min_confidence=payload.min_confidence,
        version_label=payload.version_label,
        ip_address=ip,
    )
    return APIResponse(
        data=ExportJobResponse.model_validate(job),
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/exports", response_model=APIResponse[list[ExportJobResponse]])
async def list_exports(
    request: Request,
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[list[ExportJobResponse]]:
    res = await db.execute(select(ExportJob).order_by(ExportJob.created_at.desc()).limit(50))
    jobs = list(res.scalars().all())
    return APIResponse(
        data=[ExportJobResponse.model_validate(j) for j in jobs],
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/exports/{job_id}/download")
async def download_export(
    job_id: UUID,
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FileResponse:
    res = await db.execute(select(ExportJob).where(ExportJob.id == job_id))
    job = res.scalar_one_or_none()
    if not job or not job.artifact_path or not Path(job.artifact_path).exists():
        raise AetherError("EXPORT_NOT_FOUND", "Export artifact not found", status_code=404)
    return FileResponse(
        path=job.artifact_path,
        media_type="application/zip",
        filename=Path(job.artifact_path).name,
    )
