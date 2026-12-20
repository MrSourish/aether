from collections.abc import AsyncGenerator

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.security import hash_password
from app.database.session import get_db
from app.main import app
from app.models import Base
from app.models.entities import User
from app.repositories.user_repo import UserRepository

TEST_DB_URL = "sqlite+aiosqlite:///:memory:"


class AetherTestClient(AsyncClient):
    def __init__(self, db: AsyncSession, **kwargs) -> None:
        super().__init__(**kwargs)
        self.db = db

    async def seed_user(self, *, json: dict[str, str], role: str = "admin") -> User:
        return await UserRepository(self.db).create_user(
            username=json["username"], hashed_password=hash_password(json["password"]),
            full_name=json["full_name"], role=role,
        )


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    engine = create_async_engine(TEST_DB_URL, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        yield session

    await engine.dispose()


@pytest_asyncio.fixture
async def client(db_session: AsyncSession) -> AsyncGenerator[AetherTestClient, None]:
    async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    # Reset in-memory rate limiter between tests
    mw = app.middleware_stack
    while mw is not None:
        if hasattr(mw, "_hits"):
            mw._hits.clear()
        mw = getattr(mw, "app", None)
    transport = ASGITransport(app=app)
    async with AetherTestClient(db_session, transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()
