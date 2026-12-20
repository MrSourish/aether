from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.exceptions import AetherError
from app.database.session import get_db
from app.memory.enums import MemoryCategory, MemoryValidityStatus, MemoryVerificationStatus
from app.memory.pipeline import MemoryPipeline
from app.memory.repository import MemoryRepository
from app.memory.schemas import (
    ConsolidationReport,
    MemoryCaptureRequest,
    MemoryCaptureResponse,
    MemoryLinkCreateRequest,
    MemoryLinkResponse,
    MemoryResponse,
    MemoryRetrieveRequest,
    MemoryRetrieveResponse,
    MemoryUpdateRequest,
)
from app.memory.service import MemoryService
from app.models.entities import User
from app.schemas.common import APIResponse, ResponseMeta

router = APIRouter(prefix="/memory", tags=["memory"])


@router.post("/capture", response_model=APIResponse[MemoryCaptureResponse], status_code=201)
async def capture_memory(
    payload: MemoryCaptureRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[MemoryCaptureResponse]:
    pipeline = MemoryPipeline(db)
    result = await pipeline.capture_and_store(user.id, payload)
    return APIResponse(
        data=result,
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/retrieve", response_model=APIResponse[MemoryRetrieveResponse])
async def retrieve_memories(
    payload: MemoryRetrieveRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[MemoryRetrieveResponse]:
    service = MemoryService(db)
    result = await service.retrieve_context(user.id, payload)
    return APIResponse(
        data=result,
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/items", response_model=APIResponse[list[MemoryResponse]])
async def list_memories(
    request: Request,
    category: MemoryCategory | None = None,
    validity_status: MemoryValidityStatus | None = MemoryValidityStatus.ACTIVE,
    q: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[list[MemoryResponse]]:
    repo = MemoryRepository(db)
    items = await repo.list_memories(
        owner_id=user.id,
        category=category.value if category else None,
        validity_status=validity_status.value if validity_status else None,
        query=q,
        limit=limit,
        offset=offset,
    )
    return APIResponse(
        data=[MemoryResponse.model_validate(m) for m in items],
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.patch("/items/{memory_id}", response_model=APIResponse[MemoryResponse])
async def update_memory(
    memory_id: UUID,
    payload: MemoryUpdateRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[MemoryResponse]:
    service = MemoryService(db)
    mem = await service.update_memory(user.id, memory_id, payload)
    return APIResponse(
        data=MemoryResponse.model_validate(mem),
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/items/{memory_id}/archive", response_model=APIResponse[MemoryResponse])
async def archive_memory(
    memory_id: UUID,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[MemoryResponse]:
    service = MemoryService(db)
    mem = await service.update_memory(
        user.id, memory_id, MemoryUpdateRequest(validity_status=MemoryValidityStatus.ARCHIVED)
    )
    return APIResponse(
        data=MemoryResponse.model_validate(mem),
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/items/{memory_id}/restore", response_model=APIResponse[MemoryResponse])
async def restore_memory(
    memory_id: UUID,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[MemoryResponse]:
    service = MemoryService(db)
    mem = await service.update_memory(
        user.id, memory_id, MemoryUpdateRequest(validity_status=MemoryValidityStatus.ACTIVE)
    )
    return APIResponse(
        data=MemoryResponse.model_validate(mem),
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/items/{memory_id}/confirm", response_model=APIResponse[MemoryResponse])
async def confirm_memory(
    memory_id: UUID,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[MemoryResponse]:
    service = MemoryService(db)
    mem = await service.update_memory(
        user.id, memory_id, MemoryUpdateRequest(verification_status=MemoryVerificationStatus.CONFIRMED)
    )
    return APIResponse(
        data=MemoryResponse.model_validate(mem),
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/items/{memory_id}/links", response_model=APIResponse[MemoryLinkResponse], status_code=201)
async def link_memory(
    memory_id: UUID,
    payload: MemoryLinkCreateRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[MemoryLinkResponse]:
    service = MemoryService(db)
    link = await service.link_memory(user.id, memory_id, payload)
    return APIResponse(
        data=MemoryLinkResponse.model_validate(link),
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.delete("/links/{link_id}", response_model=APIResponse[dict])
async def unlink_memory(
    link_id: UUID,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[dict]:
    repo = MemoryRepository(db)
    deleted = await repo.delete_link(user.id, link_id)
    if not deleted:
        raise AetherError("LINK_NOT_FOUND", "Memory link not found", status_code=404)
    return APIResponse(
        data={"deleted": True},
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/consolidate", response_model=APIResponse[ConsolidationReport])
async def consolidate_memories(
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[ConsolidationReport]:
    service = MemoryService(db)
    report = await service.consolidate(user.id)
    return APIResponse(
        data=report,
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/export", response_model=APIResponse[list[dict]])
async def export_memories(
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[list[dict]]:
    service = MemoryService(db)
    data = await service.export_memories(user.id)
    return APIResponse(
        data=data,
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )
