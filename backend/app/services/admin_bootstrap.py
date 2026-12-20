from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.config import Settings
from app.core.security import hash_password
from app.models.entities import User
from app.repositories.audit_repo import AuditRepository
from app.repositories.user_repo import UserRepository


async def bootstrap_admin(session: AsyncSession, config: Settings) -> User | None:
    if session.get_bind().dialect.name == "postgresql":
        await session.execute(text("SELECT pg_advisory_xact_lock(518046130902)"))

    existing_admin = await session.scalar(select(User.id).where(
        User.role == "admin", User.is_active.is_(True),
    ).limit(1))
    if existing_admin:
        return None

    username = config.AETHER_ADMIN_USERNAME
    password = config.AETHER_ADMIN_PASSWORD
    if not username or not password:
        raise RuntimeError("No active administrator. Set AETHER_ADMIN_USERNAME and AETHER_ADMIN_PASSWORD.")

    repo = UserRepository(session)
    if await repo.get_by_username(username):
        raise RuntimeError("The bootstrap admin username belongs to an existing account. Choose an unused username.")

    user = await repo.create_user(
        username=username,
        hashed_password=await run_in_threadpool(hash_password, password.get_secret_value()),
        full_name="Administrator",
        role="admin",
    )
    await AuditRepository(session).record(action="auth.bootstrap_admin", resource_type="user", actor_id=user.id)
    return user
