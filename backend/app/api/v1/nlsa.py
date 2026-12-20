from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_role
from app.database.session import get_db
from app.models.entities import User
from app.nlsa.models import ConfigurationChangeRequest, DeviceConfiguration
from app.nlsa.service import NLSAService
from app.schemas.common import APIResponse, ResponseMeta

router = APIRouter(prefix="/nlsa", tags=["nlsa-admin"])


class NLCommandRequest(BaseModel):
    instruction: str


class RollbackRequest(BaseModel):
    key: str


class DeviceRegisterRequest(BaseModel):
    device_name: str
    device_type: str = "desktop"


@router.post("/command", response_model=APIResponse[dict])
async def execute_nl_command(
    payload: NLCommandRequest,
    request: Request,
    user: User = Depends(require_role("owner", "admin")),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[dict]:
    ip = request.client.host if request.client else None
    result = await NLSAService(db).process_instruction(user.id, payload.instruction, ip_address=ip)
    return APIResponse(data=result, meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)))


@router.post("/requests/{request_id}/approve", response_model=APIResponse[dict])
async def approve_nl_request(
    request_id: UUID,
    request: Request,
    user: User = Depends(require_role("owner", "admin")),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[dict]:
    ip = request.client.host if request.client else None
    req = await NLSAService(db).approve_and_execute(user.id, request_id, ip_address=ip)
    return APIResponse(
        data={"id": str(req.id), "status": req.status, "result_message": req.result_message},
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/requests", response_model=APIResponse[list[dict]])
async def list_change_requests(
    request: Request,
    user: User = Depends(require_role("owner", "admin")),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[list[dict]]:
    rows = (
        await db.execute(
            select(ConfigurationChangeRequest)
            .where(ConfigurationChangeRequest.owner_id == user.id)
            .order_by(ConfigurationChangeRequest.created_at.desc())
        )
    ).scalars().all()
    return APIResponse(
        data=[
            {
                "id": str(r.id),
                "instruction": r.instruction,
                "action_id": r.action_id,
                "target_key": r.target_key,
                "risk_level": r.risk_level,
                "status": r.status,
            }
            for r in rows
        ],
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/configs", response_model=APIResponse[list[dict]])
async def list_configs(
    request: Request,
    user: User = Depends(require_role("owner", "admin")),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[list[dict]]:
    data = await NLSAService(db).list_configs(user.id)
    return APIResponse(data=data, meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)))


@router.post("/configs/rollback", response_model=APIResponse[dict])
async def rollback_config(
    payload: RollbackRequest,
    request: Request,
    user: User = Depends(require_role("owner", "admin")),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[dict]:
    cfg = await NLSAService(db).rollback_config(user.id, payload.key)
    return APIResponse(
        data={"key": cfg.key, "value": cfg.value_json, "version": cfg.version},
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/devices", response_model=APIResponse[dict], status_code=201)
async def register_device(
    payload: DeviceRegisterRequest,
    request: Request,
    user: User = Depends(require_role("owner", "admin")),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[dict]:
    dev = await NLSAService(db).register_device(user.id, payload.device_name, payload.device_type)
    return APIResponse(
        data={"id": str(dev.id), "device_name": dev.device_name, "sync_enabled": dev.sync_enabled},
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/devices", response_model=APIResponse[list[dict]])
async def list_devices(
    request: Request,
    user: User = Depends(require_role("owner", "admin")),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[list[dict]]:
    rows = (
        await db.execute(select(DeviceConfiguration).where(DeviceConfiguration.owner_id == user.id))
    ).scalars().all()
    return APIResponse(
        data=[{"id": str(d.id), "device_name": d.device_name, "device_type": d.device_type, "sync_enabled": d.sync_enabled} for d in rows],
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )
