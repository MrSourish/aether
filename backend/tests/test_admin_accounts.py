from secrets import token_urlsafe

import pytest
from conftest import AetherTestClient
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models.entities import User
from app.services.admin_bootstrap import bootstrap_admin


async def sign_in(client: AetherTestClient, username: str, password: str) -> dict[str, str]:
    response = await client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['data']['access_token']}"}


@pytest.mark.asyncio
async def test_admin_bootstrap_is_idempotent_and_never_claims_existing_accounts(
    db_session: AsyncSession, client: AetherTestClient,
) -> None:
    with pytest.raises(RuntimeError, match="No active administrator"):
        await bootstrap_admin(db_session, Settings(_env_file=None))

    username = "first-admin"
    password = token_urlsafe(24)
    await client.seed_user(json={"username": username.upper(), "password": password, "full_name": "Existing"}, role="user")
    config = Settings(_env_file=None, AETHER_ADMIN_USERNAME=username, AETHER_ADMIN_PASSWORD=password)
    with pytest.raises(RuntimeError, match="existing account"):
        await bootstrap_admin(db_session, config)

    admin_username = "unused-admin"
    config = Settings(_env_file=None, AETHER_ADMIN_USERNAME=admin_username, AETHER_ADMIN_PASSWORD=password)
    admin = await bootstrap_admin(db_session, config)
    assert admin and admin.role == "admin" and admin.hashed_password != password
    assert await bootstrap_admin(db_session, Settings(_env_file=None)) is None
    assert await bootstrap_admin(db_session, config) is None
    assert await db_session.scalar(select(func.count()).select_from(User).where(User.role == "admin")) == 1
    headers = await sign_in(client, admin_username, password)
    assert (await client.get("/api/v1/auth/me", headers=headers)).json()["data"]["role"] == "admin"


@pytest.mark.asyncio
async def test_only_admin_creates_users_and_can_revoke_access(client: AetherTestClient) -> None:
    path = "/api/v1/admin/users"
    admin_password = token_urlsafe(24)
    admin = await client.seed_user(json={
        "username": "admin", "password": admin_password, "full_name": "Admin",
    })
    payload = {"username": "member", "password": token_urlsafe(24)}
    assert (await client.post("/api/v1/auth/register", json=payload)).status_code == 404
    assert (await client.post(path, json=payload)).status_code == 401

    admin_headers = await sign_in(client, admin.username, admin_password)
    assert (await client.post(path, json={**payload, "role": "admin"}, headers=admin_headers)).status_code == 422
    short_secret = "test-short"
    invalid = await client.post(path, json={**payload, "password": short_secret}, headers=admin_headers)
    assert invalid.status_code == 422 and short_secret not in invalid.text

    response = await client.post(path, json=payload, headers=admin_headers)
    assert response.status_code == 201
    member = response.json()["data"]
    assert member["role"] == "user" and payload["password"] not in response.text
    assert member["full_name"] == member["username"] == "member"
    assert "email" not in member
    assert (await client.post("/api/v1/auth/login", json={
        "email": "member@example.com", "password": payload["password"],
    })).status_code == 422
    assert (await client.post(path, json={**payload, "username": payload["username"].upper()}, headers=admin_headers)).status_code == 409

    member_headers = await sign_in(client, payload["username"].upper(), payload["password"])
    assert (await client.post(path, json=payload, headers=member_headers)).status_code == 403
    assert (await client.get(path, headers=member_headers)).status_code == 403
    assert (await client.patch(f"{path}/{member['id']}", json={"is_active": False}, headers=admin_headers)).status_code == 200
    assert (await client.get("/api/v1/auth/me", headers=member_headers)).status_code == 401
    assert (await client.patch(f"{path}/{member['id']}", json={"is_active": True}, headers=admin_headers)).status_code == 200
    assert (await client.get("/api/v1/auth/me", headers=member_headers)).status_code == 401


def test_production_rejects_insecure_default_settings() -> None:
    with pytest.raises(ValidationError, match="unique random AETHER_SECRET_KEY"):
        Settings(_env_file=None, AETHER_ENV="production")
    with pytest.raises(ValidationError, match="Set both"):
        Settings(_env_file=None, AETHER_ADMIN_USERNAME="admin")


@pytest.mark.asyncio
async def test_guest_sessions_are_restricted_to_the_host(client: AetherTestClient) -> None:
    host_password, other_password = token_urlsafe(24), token_urlsafe(24)
    host = await client.seed_user(json={
        "username": "host", "full_name": "Host", "password": host_password,
    }, role="user")
    other = await client.seed_user(json={
        "username": "other", "full_name": "Other", "password": other_password,
    }, role="user")
    host_headers = await sign_in(client, host.username, host_password)
    other_headers = await sign_in(client, other.username, other_password)
    guest = await client.post("/api/v1/guest/start", json={}, headers=host_headers)
    assert guest.status_code == 201
    path = "/api/v1/guest/" + guest.json()["data"]["guest_session_id"]
    assert (await client.post(path + "/data", json={"data_type": "note"}, headers=other_headers)).status_code == 400
    assert (await client.post(path + "/close", headers=other_headers)).status_code == 404
    assert (await client.post(path + "/data", json={"data_type": "note"}, headers=host_headers)).status_code == 201
    assert (await client.post(path + "/close", headers=host_headers)).status_code == 200
