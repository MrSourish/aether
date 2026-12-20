from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import User, UserSession


class UserRepository:
    """Data access layer for users and sessions."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_email(self, email: str) -> User | None:
        result = await self.session.execute(select(User).where(User.email == email))
        exact = result.scalar_one_or_none()
        if exact:
            return exact
        matches = (await self.session.scalars(select(User).where(func.lower(User.email) == email.lower()).limit(2))).all()
        return matches[0] if len(matches) == 1 else None

    async def get_by_id(self, user_id: UUID) -> User | None:
        result = await self.session.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()

    async def create_user(
        self,
        *,
        email: str,
        hashed_password: str,
        full_name: str,
        role: str = "user",
    ) -> User:
        user = User(
            email=email,
            hashed_password=hashed_password,
            full_name=full_name,
            role=role,
        )
        self.session.add(user)
        await self.session.flush()
        return user

    async def create_session(
        self,
        *,
        user_id: UUID,
        token_jti: str,
        expires_at: datetime,
    ) -> UserSession:
        user_session = UserSession(
            user_id=user_id,
            token_jti=token_jti,
            expires_at=expires_at,
        )
        self.session.add(user_session)
        await self.session.flush()
        return user_session

    async def get_active_session(self, token_jti: str) -> UserSession | None:
        result = await self.session.execute(
            select(UserSession).where(
                UserSession.token_jti == token_jti,
                UserSession.revoked_at.is_(None),
            )
        )
        return result.scalar_one_or_none()

    async def revoke_session(self, token_jti: str) -> None:
        user_session = await self.get_active_session(token_jti)
        if user_session:
            user_session.revoked_at = datetime.now(UTC)
            await self.session.flush()
