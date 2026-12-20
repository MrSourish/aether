from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field, SecretStr, StringConstraints
from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.api.deps import get_current_user, require_role
from app.core.exceptions import AetherError
from app.core.security import create_access_token, hash_password
from app.database.session import get_db
from app.models.entities import User, UserSession
from app.models.platform import GuestDataRecord, GuestSession
from app.repositories.audit_repo import AuditRepository
from app.repositories.user_repo import UserRepository
from app.schemas.auth import Username, UserResponse
from app.schemas.common import APIResponse, ResponseMeta

router = APIRouter(tags=["admin-guest-biometrics"])
AdminUser = Annotated[User, Depends(require_role("admin"))]
Database = Annotated[AsyncSession, Depends(get_db)]


class AdminCreateUserRequest(BaseModel):
    username: Username
    password: SecretStr = Field(min_length=15, max_length=72)
    full_name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=255)] = ""
    role: Literal["user"] = "user"


class AdminUserStatus(BaseModel):
    is_active: bool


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
    admin: AdminUser,
    db: Database,
) -> APIResponse[UserResponse]:
    repo = UserRepository(db)
    if await repo.get_by_username(payload.username):
        raise AetherError("USERNAME_EXISTS", "An account with this username already exists", status_code=409)
    hashed = await run_in_threadpool(hash_password, payload.password.get_secret_value())
    try:
        async with db.begin_nested():
            user = await repo.create_user(
                username=payload.username, hashed_password=hashed,
                full_name=payload.full_name or payload.username,
            )
    except IntegrityError as error:
        raise AetherError("USERNAME_EXISTS", "An account with this username already exists", 409) from error
    await AuditRepository(db).record(
        action="auth.admin_create_user", resource_type="user", resource_id=str(user.id), actor_id=admin.id,
    )
    return APIResponse(
        data=UserResponse.model_validate(user),
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/admin/users", response_model=APIResponse[list[UserResponse]])
async def admin_list_users(
    request: Request,
    _: AdminUser,
    db: Database,
) -> APIResponse[list[UserResponse]]:
    result = await db.execute(select(User).order_by(User.created_at.desc()))
    users = [UserResponse.model_validate(u) for u in result.scalars().all()]
    return APIResponse(
        data=users,
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.patch("/admin/users/{user_id}", response_model=APIResponse[UserResponse])
async def admin_update_user_status(
    user_id: UUID, payload: AdminUserStatus, admin: AdminUser, db: Database,
) -> APIResponse[UserResponse]:
    user = await db.scalar(select(User).where(User.id == user_id, User.role != "admin").with_for_update())
    if user is None:
        raise AetherError("USER_NOT_FOUND", "Manageable user not found.", 404)
    user.is_active = payload.is_active
    if not user.is_active:
        await db.execute(update(UserSession).where(
            UserSession.user_id == user.id, UserSession.revoked_at.is_(None),
        ).values(revoked_at=datetime.now(UTC)))
    await AuditRepository(db).record(
        action="auth.admin_update_user_status", resource_type="user", resource_id=str(user.id),
        actor_id=admin.id, details={"is_active": user.is_active},
    )
    return APIResponse(data=UserResponse.model_validate(user))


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
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[dict]:
    gs = await db.get(GuestSession, session_id)
    if not gs or gs.host_user_id != user.id or gs.status != "active":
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
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[dict]:
    gs = await db.get(GuestSession, session_id)
    if not gs or gs.host_user_id != user.id:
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
