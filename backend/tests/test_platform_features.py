import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.models.entities import User


async def _create_user_and_login(client: AsyncClient, session: AsyncSession, email: str, password: str, role: str) -> str:
    session.add(User(
        email=email, hashed_password=hash_password(password), full_name=email.split("@")[0],
        role=role, is_active=True,
    ))
    await session.flush()
    resp = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return resp.json()["data"]["access_token"]


@pytest.mark.asyncio
async def test_platform_features_end_to_end(client: AsyncClient, db_session: AsyncSession) -> None:
    admin_token = await _create_user_and_login(client, db_session, "admin_e2e@example.com", "AdminPass123!", role="admin")
    user_token = await _create_user_and_login(client, db_session, "user_e2e@example.com", "UserPass123!", role="user")

    admin_hdr = {"Authorization": f"Bearer {admin_token}"}
    user_hdr = {"Authorization": f"Bearer {user_token}"}

    # 1. Non-admin cannot create users
    r_forbidden = await client.post(
        "/api/v1/admin/users",
        json={"email": "x@aether.local", "password": "Password123!", "full_name": "X", "role": "user"},
        headers=user_hdr,
    )
    assert r_forbidden.status_code == 403

    # 2. Guest Mode lifecycle: start -> add data -> close -> admin delete
    r_gs = await client.post("/api/v1/guest/start", json={"guest_label": "Visitor"}, headers=user_hdr)
    assert r_gs.status_code == 201
    gs_id = r_gs.json()["data"]["guest_session_id"]

    r_gd = await client.post(
        f"/api/v1/guest/{gs_id}/data",
        json={"data_type": "note", "content": {"text": "temp guest note"}},
        headers=user_hdr,
    )
    assert r_gd.status_code == 201

    r_close = await client.post(f"/api/v1/guest/{gs_id}/close", headers=user_hdr)
    assert r_close.status_code == 200
    assert r_close.json()["data"]["status"] == "closed_pending_admin"

    r_rev = await client.post(
        f"/api/v1/admin/guest-sessions/{gs_id}/review",
        json={"action": "delete"},
        headers=admin_hdr,
    )
    assert r_rev.status_code == 200
    assert r_rev.json()["data"]["status"] == "deleted"

    # 3. Biometric enroll & login
    r_bio = await client.post(
        "/api/v1/auth/biometrics/enroll",
        json={"biometric_type": "face", "credential_token": "face-vec-99887766", "device_name": "LaptopCam"},
        headers=user_hdr,
    )
    assert r_bio.status_code == 410
    r_bio_login = await client.post(
        "/api/v1/auth/biometrics/login",
        json={"email": "user_e2e@example.com", "biometric_type": "face", "credential_token": "face-vec-99887766"},
    )
    assert r_bio_login.status_code == 410

    # 4. Sharded Personal/Professional knowledge + cross-domain link + intent query
    r_p = await client.post(
        "/api/v1/knowledge/entries",
        json={"domain": "personal", "category": "ideas", "title": "AI Bakery", "content": "Smart bakery idea"},
        headers=user_hdr,
    )
    r_b = await client.post(
        "/api/v1/knowledge/entries",
        json={"domain": "professional", "category": "businesses", "title": "Bakery Corp", "content": "Business plan"},
        headers=user_hdr,
    )
    assert r_p.status_code == 201 and r_b.status_code == 201
    p_id, b_id = r_p.json()["data"]["id"], r_b.json()["data"]["id"]

    r_link = await client.post(
        "/api/v1/knowledge/links",
        json={"source_entry_id": p_id, "target_entry_id": b_id, "link_type": "idea_to_business"},
        headers=user_hdr,
    )
    assert r_link.status_code == 201

    r_q = await client.post("/api/v1/knowledge/query", json={"query": "my bakery idea and business"}, headers=user_hdr)
    assert r_q.status_code == 200
    assert len(r_q.json()["data"]["cross_domain_links"]) >= 1

    # 5. Per-user integrations & Universal plugins
    r_int = await client.post(
        "/api/v1/integrations/user",
        json={"domain": "professional", "provider": "email", "is_enabled": True, "config": {"imap": "mail.biz"}},
        headers=user_hdr,
    )
    assert r_int.status_code == 201

    r_plug = await client.post(
        "/api/v1/plugins/universal",
        json={"name": "fast-cache-accelerator", "version": "1.0.0", "description": "Universal speed plugin"},
        headers=admin_hdr,
    )
    assert r_plug.status_code == 201

    # 6. AI persona rename, scoped sub-bot, and device control
    r_per = await client.put("/api/v1/ai/persona", json={"ai_name": "Jarvis", "voice_style": "british"}, headers=user_hdr)
    assert r_per.status_code == 200
    assert r_per.json()["data"]["ai_name"] == "Jarvis"

    r_bot = await client.post(
        "/api/v1/sub-bots",
        json={"name": "IdeaBot", "purpose": "Track ideas", "allowed_domains": ["personal"], "allowed_categories": ["ideas"]},
        headers=user_hdr,
    )
    assert r_bot.status_code == 201
    bot_id = r_bot.json()["data"]["id"]

    r_bot_q = await client.post(f"/api/v1/sub-bots/{bot_id}/query", json={"prompt": "list ideas"}, headers=user_hdr)
    assert r_bot_q.status_code == 200
    assert r_bot_q.json()["data"]["scoped_entries_count"] >= 1

    r_dev = await client.post(
        "/api/v1/devices",
        json={"device_name": "OfficePC", "device_type": "workstation", "capabilities": ["lock", "sleep"]},
        headers=user_hdr,
    )
    assert r_dev.status_code == 201
    dev_id = r_dev.json()["data"]["id"]

    r_cmd = await client.post(
        f"/api/v1/devices/{dev_id}/command",
        json={"action": "lock", "parameters": {}},
        headers=user_hdr,
    )
    assert r_cmd.status_code == 503
    assert r_cmd.json()["error"]["code"] == "DEVICE_UNCONNECTED"
