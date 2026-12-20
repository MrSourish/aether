from uuid import UUID

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AetherError
from app.core.security import decode_access_token
from app.database.session import get_db
from app.models.entities import User
from app.repositories.user_repo import UserRepository

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user_with_jti(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> tuple[User, str]:
    if not credentials:
        raise AetherError("UNAUTHORIZED", "Authentication credentials required", status_code=401)

    try:
        payload = decode_access_token(credentials.credentials)
    except jwt.PyJWTError as exc:
        raise AetherError("INVALID_TOKEN", "Invalid or expired token", status_code=401) from exc

    user_id = payload.get("sub")
    jti = payload.get("jti")
    if not isinstance(user_id, str) or not isinstance(jti, str):
        raise AetherError("INVALID_TOKEN", "Malformed token payload", status_code=401)
    try:
        subject = UUID(user_id)
    except ValueError as exc:
        raise AetherError("INVALID_TOKEN", "Malformed token payload", status_code=401) from exc

    repo = UserRepository(db)
    active_session = await repo.get_active_session(jti)
    if not active_session or active_session.user_id != subject:
        raise AetherError("SESSION_REVOKED", "Session has been revoked or expired", status_code=401)

    user = await repo.get_by_id(subject)
    if not user or not user.is_active:
        raise AetherError("UNAUTHORIZED", "User not found or inactive", status_code=401)

    return user, jti


async def get_current_user(
    auth: tuple[User, str] = Depends(get_current_user_with_jti),
) -> User:
    return auth[0]


def require_role(*allowed_roles: str):
    """Dependency factory enforcing role-based access control."""

    async def _role_guard(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed_roles:
            raise AetherError("FORBIDDEN", "Insufficient permissions", status_code=403)
        return user

    return _role_guard
