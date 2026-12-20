from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, File, Request, UploadFile
from pydantic import BaseModel, ConfigDict
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.database.session import get_db
from app.ingestion.service import ImportService
from app.models.entities import User
from app.schemas.common import APIResponse, ResponseMeta

router = APIRouter(prefix="/imports", tags=["imports"])


class ImportJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source_type: str
    source_name: str
    status: str
    items_processed: int
    metadata_json: dict[str, Any]
    completed_at: datetime | None = None
    created_at: datetime


@router.post("/upload", response_model=APIResponse[ImportJobResponse], status_code=201)
async def upload_import_file(
    request: Request,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[ImportJobResponse]:
    content = await file.read()
    service = ImportService(db)
    ip = request.client.host if request.client else None
    job = await service.process_upload(
        owner_id=user.id,
        filename=file.filename or "upload.txt",
        content=content,
        ip_address=ip,
    )
    return APIResponse(
        data=ImportJobResponse.model_validate(job),
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/jobs", response_model=APIResponse[list[ImportJobResponse]])
async def list_import_jobs(
    request: Request,
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[list[ImportJobResponse]]:
    service = ImportService(db)
    jobs = await service.list_jobs()
    return APIResponse(
        data=[ImportJobResponse.model_validate(j) for j in jobs],
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )
