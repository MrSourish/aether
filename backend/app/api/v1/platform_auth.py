from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_role
from app.core.exceptions import AetherError
from app.core.security import create_access_token, hash_password
from app.database.session import get_db
from app.models.entities import User
from app.models.platform import GuestDataRecord, GuestSession
from app.repositories.user_repo import UserRepository
from app.schemas.auth import UserResponse
from app.schemas.common import APIResponse, ResponseMeta

router = APIRouter(tags=["admin-guest-biometrics"])


class AdminCreateUserRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str = Field(min_length=1, max_length=255)
    role: str = Field(default="user", pattern="^(admin|user|owner)$")


class GuestStartRequest(BaseModel):
    guest_label: str = Field(default="Guest", max_length=128)


class GuestDataCreateRequest(BaseModel):
    data_type: str = Field(min_length=1, max_length=64)
    content: dict = Field(default_factory=dict)


class AdminGuestReviewRequest(BaseModel):
    action: str = Field(pattern="^(keep|delete)$")


@router.post("/admin/users", response_model=APIResponse[UserResponse], status_code=201)
async def admin_create_user(
    payload: AdminCreateUserRequest,
    request: Request,
    _: User = Depends(require_role("admin")),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[UserResponse]:
    repo = UserRepository(db)
    if await repo.get_by_email(payload.email):
        raise AetherError("EMAIL_EXISTS", "An account with this email already exists", status_code=409)
    user = await repo.create_user(
        email=payload.email,
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name,
        role=payload.role,
    )
    return APIResponse(
        data=UserResponse.model_validate(user),
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/admin/users", response_model=APIResponse[list[UserResponse]])
async def admin_list_users(
    request: Request,
    _: User = Depends(require_role("admin")),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[list[UserResponse]]:
    result = await db.execute(select(User).order_by(User.created_at.desc()))
    users = [UserResponse.model_validate(u) for u in result.scalars().all()]
    return APIResponse(
        data=users,
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/guest/start", response_model=APIResponse[dict], status_code=201)
async def start_guest_session(
    payload: GuestStartRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[dict]:
    token, jti, expires_at = create_access_token(subject=str(user.id), role="guest")
    guest_session = GuestSession(
        host_user_id=user.id,
        guest_label=payload.guest_label,
        token_jti=jti,
        status="active",
    )
    db.add(guest_session)
    await db.flush()
    return APIResponse(
        data={
            "guest_session_id": str(guest_session.id),
            "guest_token": token,
            "expires_at": expires_at.isoformat(),
            "status": guest_session.status,
        },
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/guest/{session_id}/data", response_model=APIResponse[dict], status_code=201)
async def add_guest_data(
    session_id: UUID,
    payload: GuestDataCreateRequest,
    request: Request,
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[dict]:
    gs = await db.get(GuestSession, session_id)
    if not gs or gs.status != "active":
        raise AetherError("GUEST_SESSION_CLOSED", "Guest session is not active", status_code=400)
    record = GuestDataRecord(
        guest_session_id=gs.id,
        data_type=payload.data_type,
        content=payload.content,
        visible_to_guest=True,
    )
    db.add(record)
    await db.flush()
    return APIResponse(
        data={"record_id": str(record.id), "guest_session_id": str(gs.id)},
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/guest/{session_id}/close", response_model=APIResponse[dict])
async def close_guest_session(
    session_id: UUID,
    request: Request,
    _: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[dict]:
    gs = await db.get(GuestSession, session_id)
    if not gs:
        raise AetherError("NOT_FOUND", "Guest session not found", status_code=404)
    gs.status = "closed_pending_admin"
    gs.closed_at = datetime.now(UTC)

    # Immediately hide all guest data from guest/host view while retaining for Admin review
    result = await db.execute(select(GuestDataRecord).where(GuestDataRecord.guest_session_id == gs.id))
    for rec in result.scalars().all():
        rec.visible_to_guest = False

    await db.flush()
    return APIResponse(
        data={"guest_session_id": str(gs.id), "status": gs.status, "guest_data_cleared": True},
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/admin/guest-sessions", response_model=APIResponse[list[dict]])
async def admin_list_guest_sessions(
    request: Request,
    _: User = Depends(require_role("admin")),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[list[dict]]:
    result = await db.execute(select(GuestSession).order_by(GuestSession.created_at.desc()))
    sessions = [
        {
            "id": str(s.id),
            "host_user_id": str(s.host_user_id),
            "guest_label": s.guest_label,
            "status": s.status,
            "closed_at": s.closed_at.isoformat() if s.closed_at else None,
        }
        for s in result.scalars().all()
    ]
    return APIResponse(
        data=sessions,
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/admin/guest-sessions/{session_id}/review", response_model=APIResponse[dict])
async def admin_review_guest_session(
    session_id: UUID,
    payload: AdminGuestReviewRequest,
    request: Request,
    admin: User = Depends(require_role("admin")),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[dict]:
    gs = await db.get(GuestSession, session_id)
    if not gs:
        raise AetherError("NOT_FOUND", "Guest session not found", status_code=404)

    gs.admin_reviewed_by = admin.id
    gs.admin_reviewed_at = datetime.now(UTC)
    if payload.action == "delete":
        await db.execute(delete(GuestDataRecord).where(GuestDataRecord.guest_session_id == gs.id))
        gs.status = "deleted"
    else:
        gs.status = "kept"

    await db.flush()
    return APIResponse(
        data={"guest_session_id": str(gs.id), "status": gs.status},
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/auth/biometrics/enroll", deprecated=True)
@router.post("/auth/biometrics/login", deprecated=True)
async def retired_biometric_token():
    raise AetherError("PASSKEY_REQUIRED", "Use the device passkey sign-in flow.", 410)
