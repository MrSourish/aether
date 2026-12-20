from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.exceptions import AetherError
from app.database.session import get_db
from app.intelligence.analytics import IntelligenceAnalyticsService
from app.intelligence.enums import IntelligenceCategory
from app.intelligence.extractor import IntelligenceExtractor
from app.intelligence.repository import IntelligenceRepository
from app.intelligence.schemas import (
    AnalyticsSummaryResponse,
    ContradictionResolveRequest,
    ContradictionResponse,
    ExtractionRequest,
    ExtractionResponse,
    IntelligenceCreateRequest,
    IntelligenceHistoryResponse,
    IntelligenceResponse,
    IntelligenceUpdateRequest,
    IntelligenceVerifyRequest,
)
from app.intelligence.service import IntelligenceService
from app.models.entities import User
from app.schemas.common import APIResponse, ResponseMeta

router = APIRouter(prefix="/intelligence", tags=["intelligence"])


@router.post("/records", response_model=APIResponse[IntelligenceResponse], status_code=201)
async def create_intelligence_record(
    payload: IntelligenceCreateRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[IntelligenceResponse]:
    service = IntelligenceService(db)
    ip = request.client.host if request.client else None
    record = await service.create_record(user.id, payload, ip_address=ip)
    return APIResponse(
        data=IntelligenceResponse.model_validate(record),
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/records", response_model=APIResponse[list[IntelligenceResponse]])
async def list_intelligence_records(
    request: Request,
    category: IntelligenceCategory | None = None,
    subcategory: str | None = None,
    verification_status: str | None = None,
    validity_status: str | None = None,
    q: str | None = None,
    sort_by: str = Query(default="observed_at"),
    sort_desc: bool = True,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[list[IntelligenceResponse]]:
    repo = IntelligenceRepository(db)
    records = await repo.list_records(
        owner_id=user.id,
        category=category.value if category else None,
        subcategory=subcategory,
        verification_status=verification_status,
        validity_status=validity_status,
        query=q,
        sort_by=sort_by,
        sort_desc=sort_desc,
        limit=limit,
        offset=offset,
    )
    return APIResponse(
        data=[IntelligenceResponse.model_validate(r) for r in records],
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/records/{record_id}", response_model=APIResponse[IntelligenceResponse])
async def get_intelligence_record(
    record_id: UUID,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[IntelligenceResponse]:
    repo = IntelligenceRepository(db)
    record = await repo.get_record(user.id, record_id)
    if not record:
        raise AetherError("RECORD_NOT_FOUND", "Intelligence record not found", status_code=404)
    return APIResponse(
        data=IntelligenceResponse.model_validate(record),
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.patch("/records/{record_id}", response_model=APIResponse[IntelligenceResponse])
async def update_intelligence_record(
    record_id: UUID,
    payload: IntelligenceUpdateRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[IntelligenceResponse]:
    service = IntelligenceService(db)
    ip = request.client.host if request.client else None
    record = await service.update_record(user.id, record_id, payload, ip_address=ip)
    return APIResponse(
        data=IntelligenceResponse.model_validate(record),
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/records/{record_id}/verify", response_model=APIResponse[IntelligenceResponse])
async def verify_intelligence_record(
    record_id: UUID,
    payload: IntelligenceVerifyRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[IntelligenceResponse]:
    service = IntelligenceService(db)
    ip = request.client.host if request.client else None
    record = await service.verify_record(user.id, record_id, payload, ip_address=ip)
    return APIResponse(
        data=IntelligenceResponse.model_validate(record),
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/records/{record_id}/archive", response_model=APIResponse[IntelligenceResponse])
async def archive_intelligence_record(
    record_id: UUID,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[IntelligenceResponse]:
    service = IntelligenceService(db)
    record = await service.archive_record(user.id, record_id)
    return APIResponse(
        data=IntelligenceResponse.model_validate(record),
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/records/{record_id}/history", response_model=APIResponse[list[IntelligenceHistoryResponse]])
async def get_record_history(
    record_id: UUID,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[list[IntelligenceHistoryResponse]]:
    repo = IntelligenceRepository(db)
    record = await repo.get_record(user.id, record_id)
    if not record:
        raise AetherError("RECORD_NOT_FOUND", "Intelligence record not found", status_code=404)
    history = await repo.list_history(record_id)
    return APIResponse(
        data=[IntelligenceHistoryResponse.model_validate(h) for h in history],
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/extract", response_model=APIResponse[ExtractionResponse], status_code=201)
async def extract_intelligence(
    payload: ExtractionRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[ExtractionResponse]:
    extractor = IntelligenceExtractor(db)
    result = await extractor.run(user.id, payload)
    return APIResponse(
        data=result,
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/contradictions", response_model=APIResponse[list[ContradictionResponse]])
async def list_contradictions(
    request: Request,
    status: str | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[list[ContradictionResponse]]:
    repo = IntelligenceRepository(db)
    items = await repo.list_contradictions(user.id, status=status)
    return APIResponse(
        data=[ContradictionResponse.model_validate(c) for c in items],
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/contradictions/{contradiction_id}/resolve", response_model=APIResponse[ContradictionResponse])
async def resolve_contradiction(
    contradiction_id: UUID,
    payload: ContradictionResolveRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[ContradictionResponse]:
    service = IntelligenceService(db)
    item = await service.resolve_contradiction(user.id, contradiction_id, payload)
    return APIResponse(
        data=ContradictionResponse.model_validate(item),
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/analytics/summary", response_model=APIResponse[AnalyticsSummaryResponse])
async def get_analytics_summary(
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[AnalyticsSummaryResponse]:
    analytics = IntelligenceAnalyticsService(db)
    summary = await analytics.get_summary(user.id)
    return APIResponse(
        data=summary,
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )
