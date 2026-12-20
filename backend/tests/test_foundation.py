import pytest
from httpx import AsyncClient
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.database.session import check_db_health
from app.repositories.user_repo import UserRepository


@pytest.mark.asyncio
async def test_health_and_config(client: AsyncClient) -> None:
    health_res = await client.get("/api/v1/health")
    assert health_res.status_code == 200
    body = health_res.json()
    assert body["status"] == "ok"
    assert body["data"]["service"] == "AETHER"
    assert body["data"]["database"] == "connected"

    config_res = await client.get("/api/v1/config")
    assert config_res.status_code == 200
    assert config_res.json()["data"]["app_name"] == "AETHER"


@pytest.mark.asyncio
async def test_database_connection_and_crud(db_session: AsyncSession) -> None:
    assert await check_db_health(db_session) is True

    repo = UserRepository(db_session)
    user = await repo.create_user(
        email="crud@aether.local",
        hashed_password="hashed-value",
        full_name="CRUD User",
    )
    fetched = await repo.get_by_email("crud@aether.local")
    assert fetched is not None
    assert fetched.id == user.id
    assert fetched.full_name == "CRUD User"


@pytest.mark.asyncio
async def test_auth_lifecycle_and_permissions(client: AsyncClient) -> None:
    # Unauthenticated access to protected endpoints must fail
    assert (await client.get("/api/v1/auth/me")).status_code == 401
    assert (await client.get("/api/v1/status")).status_code == 401

    # Register
    reg_res = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "owner@aether.dev",
            "password": "strong-password-123",
            "full_name": "AETHER Owner",
        },
    )
    assert reg_res.status_code == 201
    assert reg_res.json()["data"]["email"] == "owner@aether.dev"

    # Login
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": "owner@aether.dev", "password": "strong-password-123"},
    )
    assert login_res.status_code == 200
    token = login_res.json()["data"]["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Protected /me and /status
    me_res = await client.get("/api/v1/auth/me", headers=headers)
    assert me_res.status_code == 200
    assert me_res.json()["data"]["role"] == "owner"

    status_res = await client.get("/api/v1/status", headers=headers)
    assert status_res.status_code == 200
    assert status_res.json()["data"]["database_connected"] is True

    # Logout revokes session
    logout_res = await client.post("/api/v1/auth/logout", headers=headers)
    assert logout_res.status_code == 200
    assert (await client.get("/api/v1/auth/me", headers=headers)).status_code == 401


@pytest.mark.asyncio
async def test_standardized_error_handling(client: AsyncClient) -> None:
    res = await client.post(
        "/api/v1/auth/login",
        json={"email": "not-an-email", "password": ""},
    )
    assert res.status_code == 422
    payload = res.json()
    assert payload["status"] == "error"
    assert payload["error"]["code"] == "VALIDATION_ERROR"


def test_configuration_validation() -> None:
    with pytest.raises(ValidationError):
        Settings(AETHER_SECRET_KEY="too-short")
