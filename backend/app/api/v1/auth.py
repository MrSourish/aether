from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_current_user_with_jti
from app.database.session import get_db
from app.models.entities import User
from app.schemas.auth import (
    TokenResponse,
    UserLoginRequest,
    UserRegisterRequest,
    UserResponse,
)
from app.schemas.common import APIResponse, ResponseMeta
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=APIResponse[UserResponse], status_code=201)
async def register(
    payload: UserRegisterRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> APIResponse[UserResponse]:
    service = AuthService(db)
    ip = request.client.host if request.client else None
    user = await service.register(payload, ip_address=ip)
    return APIResponse(
        data=UserResponse.model_validate(user),
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/login", response_model=APIResponse[TokenResponse])
async def login(
    payload: UserLoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> APIResponse[TokenResponse]:
    service = AuthService(db)
    ip = request.client.host if request.client else None
    token_data = await service.login(payload, ip_address=ip)
    return APIResponse(
        data=token_data,
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.post("/logout", response_model=APIResponse[dict])
async def logout(
    request: Request,
    auth: tuple[User, str] = Depends(get_current_user_with_jti),
    db: AsyncSession = Depends(get_db),
) -> APIResponse[dict]:
    user, jti = auth
    service = AuthService(db)
    ip = request.client.host if request.client else None
    await service.logout(jti, user, ip_address=ip)
    return APIResponse(
        data={"logged_out": True},
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )


@router.get("/me", response_model=APIResponse[UserResponse])
async def get_me(
    request: Request,
    user: User = Depends(get_current_user),
) -> APIResponse[UserResponse]:
    return APIResponse(
        data=UserResponse.model_validate(user),
        meta=ResponseMeta(request_id=getattr(request.state, "request_id", None)),
    )
