from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.exceptions import AetherError
from app.database.session import get_db
from app.models.entities import User
from app.models.platform import AIPersona, KnowledgeEntry, ManagedDevice, SubBot
from app.schemas.common import APIResponse, ResponseMeta

router = APIRouter(tags=["persona-bots-devices"])


class AIPersonaUpdate(BaseModel):
    ai_name: str = Field(min_length=1, max_length=64)
    voice_style: str = Field(default="neutral", max_length=64)
    preferences: dict = Field(default_factory=dict)


class SubBotCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    purpose: str = Field(min_length=1, max_length=2000)
    allowed_domains: list[Literal["personal", "professional"]] = Field(default_factory=list, max_length=2)
    allowed_categories: list[str] = Field(default_factory=list, max_length=25)


class SubBotQuery(BaseModel):
    prompt: str = Field(min_length=1)


class DeviceRegister(BaseModel):
    device_name: str = Field(min_length=1, max_length=128)
    device_type: str = Field(min_length=1, max_length=64)
    capabilities: list[str] = Field(default_factory=list)


class DeviceCommand(BaseModel):
    action: str = Field(min_length=1, max_length=128)
    parameters: dict = Field(default_factory=dict)


@router.put("/ai/persona", response_model=APIResponse[dict])
async def update_ai_persona(
    payload: AIPersonaUpdate,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[dict]:
    res = await db.execute(select(AIPersona).where(AIPersona.user_id == user.id))
    persona = res.scalar_one_or_none()
    if persona:
        persona.ai_name = payload.ai_name
        persona.voice_style = payload.voice_style
        persona.preferences = payload.preferences
    else:
        persona = AIPersona(
            user_id=user.id,
            ai_name=payload.ai_name,
            voice_style=payload.voice_style,
            preferences=payload.preferences,
        )
        db.add(persona)
    await db.flush()
    return APIResponse(
        data={"ai_name": persona.ai_name, "voice_style": persona.voice_style},
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/ai/persona", response_model=APIResponse[dict])
async def get_ai_persona(
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[dict]:
    res = await db.execute(select(AIPersona).where(AIPersona.user_id == user.id))
    persona = res.scalar_one_or_none()
    return APIResponse(
        data={
            "ai_name": persona.ai_name if persona else "AETHER",
            "voice_style": persona.voice_style if persona else "neutral",
        },
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/sub-bots", response_model=APIResponse[dict], status_code=201)
async def create_sub_bot(
    payload: SubBotCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[dict]:
    bot = SubBot(
        user_id=user.id,
        name=payload.name,
        purpose=payload.purpose,
        allowed_domains=payload.allowed_domains,
        allowed_categories=payload.allowed_categories,
        is_active=True,
    )
    db.add(bot)
    await db.flush()
    return APIResponse(
        data={
            "id": str(bot.id),
            "name": bot.name,
            "allowed_domains": bot.allowed_domains,
            "allowed_categories": bot.allowed_categories,
        },
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/sub-bots", response_model=APIResponse[list[dict]])
async def list_sub_bots(
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[list[dict]]:
    res = await db.execute(select(SubBot).where(SubBot.user_id == user.id))
    return APIResponse(
        data=[
            {
                "id": str(b.id),
                "name": b.name,
                "purpose": b.purpose,
                "allowed_domains": b.allowed_domains,
                "allowed_categories": b.allowed_categories,
                "is_active": b.is_active,
            }
            for b in res.scalars().all()
        ],
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/sub-bots/{bot_id}/query", response_model=APIResponse[dict])
async def query_sub_bot(
    bot_id: UUID,
    payload: SubBotQuery,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[dict]:
    bot = await db.get(SubBot, bot_id)
    if not bot or bot.user_id != user.id or not bot.is_active:
        raise AetherError("NOT_FOUND", "Sub-bot not found or inactive", status_code=404)

    stmt = select(KnowledgeEntry).where(KnowledgeEntry.user_id == user.id)
    stmt = stmt.where(KnowledgeEntry.domain.in_(bot.allowed_domains))
    if bot.allowed_categories:
        stmt = stmt.where(KnowledgeEntry.category.in_(bot.allowed_categories))

    res = await db.execute(stmt.limit(20))
    scoped_entries = [
        {"id": str(e.id), "domain": e.domain, "category": e.category, "title": e.title}
        for e in res.scalars().all()
    ]
    return APIResponse(
        data={
            "sub_bot": bot.name,
            "prompt": payload.prompt,
            "scoped_entries_count": len(scoped_entries),
            "scoped_entries": scoped_entries,
        },
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/devices", response_model=APIResponse[dict], status_code=201)
async def register_device(
    payload: DeviceRegister,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[dict]:
    device = ManagedDevice(
        user_id=user.id,
        device_name=payload.device_name,
        device_type=payload.device_type,
        status="unconnected",
        capabilities=payload.capabilities,
    )
    db.add(device)
    await db.flush()
    return APIResponse(
        data={"id": str(device.id), "device_name": device.device_name, "status": device.status},
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/devices", response_model=APIResponse[list[dict]])
async def list_devices(
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[list[dict]]:
    res = await db.execute(select(ManagedDevice).where(ManagedDevice.user_id == user.id))
    return APIResponse(
        data=[
            {
                "id": str(d.id),
                "device_name": d.device_name,
                "device_type": d.device_type,
                "status": "unconnected",
                "capabilities": d.capabilities,
            }
            for d in res.scalars().all()
        ],
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/devices/{device_id}/command", response_model=APIResponse[dict])
async def send_device_command(
    device_id: UUID,
    payload: DeviceCommand,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[dict]:
    device = await db.get(ManagedDevice, device_id)
    if not device or device.user_id != user.id:
        raise AetherError("NOT_FOUND", "Device not found", status_code=404)
    raise AetherError("DEVICE_UNCONNECTED", "This device has no connected command runner.", 503)
