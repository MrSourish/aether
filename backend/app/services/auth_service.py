from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.exceptions import AetherError
from app.core.security import create_access_token, verify_password
from app.models.entities import User
from app.repositories.audit_repo import AuditRepository
from app.repositories.user_repo import UserRepository
from app.schemas.auth import TokenResponse, UserLoginRequest


class AuthService:
    """Handles login, logout, and audit logging."""

    def __init__(self, session: AsyncSession) -> None:
        self.users = UserRepository(session)
        self.audit = AuditRepository(session)

    async def login(self, payload: UserLoginRequest, ip_address: str | None = None) -> TokenResponse:
        user = await self.users.get_by_username(payload.username)
        if not user or not user.is_active or not await run_in_threadpool(verify_password, payload.password, user.hashed_password):
            await self.audit.record(
                action="auth.login_failed",
                resource_type="user",
                ip_address=ip_address,
                details={"username": payload.username},
            )
            raise AetherError("INVALID_CREDENTIALS", "Invalid username or password", status_code=401)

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
