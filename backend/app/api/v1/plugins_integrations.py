from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_role
from app.core.exceptions import AetherError
from app.database.session import get_db
from app.models.entities import User
from app.models.platform import UniversalPlugin, UserIntegration
from app.schemas.common import APIResponse, ResponseMeta

router = APIRouter(tags=["integrations-plugins"])


class UserIntegrationUpsert(BaseModel):
    domain: str = Field(pattern="^(personal|professional)$")
    provider: str = Field(min_length=1, max_length=64)
    is_enabled: bool = True
    config: dict = Field(default_factory=dict)


class UniversalPluginCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    version: str = Field(default="1.0.0", max_length=32)
    description: str | None = None
    is_enabled: bool = True
    config: dict = Field(default_factory=dict)


@router.post("/integrations/user", response_model=APIResponse[dict], status_code=201)
async def upsert_user_integration(
    payload: UserIntegrationUpsert,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[dict]:
    res = await db.execute(
        select(UserIntegration).where(
            UserIntegration.user_id == user.id,
            UserIntegration.domain == payload.domain,
            UserIntegration.provider == payload.provider,
        )
    )
    existing = res.scalar_one_or_none()
    if existing:
        existing.is_enabled = payload.is_enabled
        existing.config = payload.config
        item = existing
    else:
        item = UserIntegration(
            user_id=user.id,
            domain=payload.domain,
            provider=payload.provider,
            is_enabled=payload.is_enabled,
            config=payload.config,
        )
        db.add(item)
    await db.flush()
    return APIResponse(
        data={"id": str(item.id), "domain": item.domain, "provider": item.provider, "is_enabled": item.is_enabled},
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/integrations/user", response_model=APIResponse[list[dict]])
async def list_user_integrations(
    request: Request,
    domain: str | None = Query(default=None, pattern="^(personal|professional)$"),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[list[dict]]:
    stmt = select(UserIntegration).where(UserIntegration.user_id == user.id)
    if domain:
        stmt = stmt.where(UserIntegration.domain == domain)
    res = await db.execute(stmt)
    return APIResponse(
        data=[
            {"id": str(i.id), "domain": i.domain, "provider": i.provider, "is_enabled": i.is_enabled}
            for i in res.scalars().all()
        ],
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/plugins/universal", response_model=APIResponse[dict], status_code=201)
async def install_universal_plugin(
    payload: UniversalPluginCreate,
    request: Request,
    _: User = Depends(require_role("admin")),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[dict]:
    res = await db.execute(select(UniversalPlugin).where(UniversalPlugin.name == payload.name))
    if res.scalar_one_or_none():
        raise AetherError("PLUGIN_EXISTS", "Universal plugin already installed", status_code=409)
    plugin = UniversalPlugin(
        name=payload.name,
        version=payload.version,
        description=payload.description,
        is_enabled=payload.is_enabled,
        config=payload.config,
    )
    db.add(plugin)
    await db.flush()
    return APIResponse(
        data={"id": str(plugin.id), "name": plugin.name, "version": plugin.version, "is_enabled": plugin.is_enabled},
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/plugins/universal", response_model=APIResponse[list[dict]])
async def list_universal_plugins(
    request: Request,
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[list[dict]]:
    res = await db.execute(select(UniversalPlugin).where(UniversalPlugin.is_enabled.is_(True)))
    return APIResponse(
        data=[
            {"id": str(p.id), "name": p.name, "version": p.version, "description": p.description}
            for p in res.scalars().all()
        ],
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )
