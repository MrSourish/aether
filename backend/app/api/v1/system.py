from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_role
from app.core.config import settings
from app.database.session import check_db_health, get_db
from app.models.entities import User
from app.schemas.common import (
    APIResponse,
    HealthData,
    PublicConfigData,
    ResponseMeta,
    SystemStatusData,
)

router = APIRouter(tags=["system"])


@router.get("/health", response_model=APIResponse[HealthData])
async def health_check(request: Request, db: AsyncSession = Depends(get_db)) -> APIResponse[HealthData]:
    """Service and database healthcheck."""
    db_ok = False
    try:
        db_ok = await check_db_health(db)
    except Exception:
        db_ok = False

    return APIResponse(
        data=HealthData(
            service=settings.AETHER_APP_NAME,
            version=settings.AETHER_VERSION,
            environment=settings.AETHER_ENV,
            database="connected" if db_ok else "disconnected",
        ),
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/config", response_model=APIResponse[PublicConfigData])
async def get_public_config(request: Request) -> APIResponse[PublicConfigData]:
    """Return non-sensitive application configuration."""
    return APIResponse(
        data=PublicConfigData(
            app_name=settings.AETHER_APP_NAME,
            version=settings.AETHER_VERSION,
            environment=settings.AETHER_ENV,
            default_ai_provider=settings.AETHER_AI_DEFAULT_PROVIDER,
            rate_limit_per_minute=settings.AETHER_RATE_LIMIT_PER_MINUTE,
        ),
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/status", response_model=APIResponse[SystemStatusData])
async def get_system_status(
    request: Request,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_role("owner", "admin")),
) -> APIResponse[SystemStatusData]:
    """Protected system status endpoint for owner/admin."""
    db_ok = await check_db_health(db)
    return APIResponse(
        data=SystemStatusData(
            service=settings.AETHER_APP_NAME,
            database_connected=db_ok,
            ai_provider=settings.AETHER_AI_DEFAULT_PROVIDER,
            storage_path=settings.AETHER_STORAGE_PATH,
        ),
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )
