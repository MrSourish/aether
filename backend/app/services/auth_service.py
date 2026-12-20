from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AetherError
from app.core.security import create_access_token, hash_password, verify_password
from app.models.entities import User
from app.repositories.audit_repo import AuditRepository
from app.repositories.user_repo import UserRepository
from app.schemas.auth import TokenResponse, UserLoginRequest, UserRegisterRequest


class AuthService:
    """Handles user registration, login, logout, and audit logging."""

    def __init__(self, session: AsyncSession) -> None:
        self.users = UserRepository(session)
        self.audit = AuditRepository(session)

    async def register(self, payload: UserRegisterRequest, ip_address: str | None = None) -> User:
        existing = await self.users.get_by_email(payload.email)
        if existing:
            raise AetherError("EMAIL_EXISTS", "An account with this email already exists", status_code=409)

        user = await self.users.create_user(
            email=payload.email,
            hashed_password=hash_password(payload.password),
            full_name=payload.full_name,
            role="owner",
        )
        await self.audit.record(
            action="auth.register",
            resource_type="user",
            actor_id=user.id,
            resource_id=str(user.id),
            ip_address=ip_address,
        )
        return user

    async def login(self, payload: UserLoginRequest, ip_address: str | None = None) -> TokenResponse:
        user = await self.users.get_by_email(payload.email)
        if not user or not verify_password(payload.password, user.hashed_password):
            await self.audit.record(
                action="auth.login_failed",
                resource_type="user",
                ip_address=ip_address,
                details={"email": payload.email},
            )
            raise AetherError("INVALID_CREDENTIALS", "Invalid email or password", status_code=401)

        if not user.is_active:
            raise AetherError("USER_INACTIVE", "User account is inactive", status_code=403)

        user.last_login_at = datetime.now(UTC)
        token, jti, expires_at = create_access_token(subject=str(user.id), role=user.role)
        await self.users.create_session(user_id=user.id, token_jti=jti, expires_at=expires_at)
        await self.audit.record(
            action="auth.login_success",
            resource_type="user",
            actor_id=user.id,
            resource_id=str(user.id),
            ip_address=ip_address,
        )
        return TokenResponse(access_token=token, expires_at=expires_at)

    async def logout(self, token_jti: str, user: User, ip_address: str | None = None) -> None:
        await self.users.revoke_session(token_jti)
        await self.audit.record(
            action="auth.logout",
            resource_type="user",
            actor_id=user.id,
            resource_id=str(user.id),
            ip_address=ip_address,
        )
