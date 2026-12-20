from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai_gateway.base import AIProviderError, AITaskType
from app.ai_gateway.context_builder import ContextBuilder
from app.ai_gateway.registry import ai_registry
from app.api.deps import get_current_user, require_role
from app.core.exceptions import AetherError
from app.database.session import get_db
from app.models.entities import User
from app.schemas.common import APIResponse, ResponseMeta

router = APIRouter(prefix="/ai", tags=["ai-gateway"])


class ProviderToggleRequest(BaseModel):
    is_active: bool


class TaskRouteRequest(BaseModel):
    task: AITaskType
    provider_name: str
    model: str | None = None


class ContextPreviewRequest(BaseModel):
    query: str
    memory_limit: int = 5
    intelligence_limit: int = 5


@router.get("/providers", response_model=APIResponse[dict])
async def list_providers(
    request: Request,
    _: User = Depends(require_role("owner", "admin")),
) -> APIResponse[dict]:
    return APIResponse(
        data=ai_registry.list_status(),
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/providers/{name}/toggle", response_model=APIResponse[dict])
async def toggle_provider(
    name: str,
    payload: ProviderToggleRequest,
    request: Request,
    _: User = Depends(require_role("owner", "admin")),
) -> APIResponse[dict]:
    try:
        ai_registry.set_provider_active(name, payload.is_active)
    except AIProviderError as exc:
        raise AetherError(exc.code, exc.message, status_code=404) from exc
    return APIResponse(
        data={"provider": name, "is_active": payload.is_active},
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/providers/{name}/health", response_model=APIResponse[dict])
async def check_provider_health(
    name: str,
    request: Request,
    _: User = Depends(require_role("owner", "admin")),
) -> APIResponse[dict]:
    try:
        provider = ai_registry.get_provider(name)
    except AIProviderError as exc:
        raise AetherError(exc.code, exc.message, status_code=404) from exc
    healthy = await provider.health_check()
    return APIResponse(
        data={"provider": name, "healthy": healthy},
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/routing", response_model=APIResponse[dict])
async def set_task_route(
    payload: TaskRouteRequest,
    request: Request,
    _: User = Depends(require_role("owner", "admin")),
) -> APIResponse[dict]:
    try:
        ai_registry.set_task_route(payload.task, payload.provider_name, payload.model)
    except AIProviderError as exc:
        raise AetherError(exc.code, exc.message, status_code=400) from exc
    return APIResponse(
        data={"task": payload.task.value, "provider": payload.provider_name, "model": payload.model},
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/context", response_model=APIResponse[dict])
async def preview_context(
    payload: ContextPreviewRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[dict]:
    builder = ContextBuilder(db)
    ctx = await builder.build_context(
        user.id,
        payload.query,
        memory_limit=payload.memory_limit,
        intelligence_limit=payload.intelligence_limit,
    )
    return APIResponse(
        data=ctx,
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )
