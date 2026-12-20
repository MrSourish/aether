import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_nlsa_commands_approvals_rollback_and_devices(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={"email": "nlsa@aether.dev", "password": "strong-password-123", "full_name": "NLSA Owner"},
    )
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": "nlsa@aether.dev", "password": "strong-password-123"},
    )
    headers = {"Authorization": f"Bearer {login_res.json()['data']['access_token']}"}

    # 1. Ambiguous command -> clarification
    amb = await client.post("/api/v1/nlsa/command", headers=headers, json={"instruction": "Change the API"})
    assert amb.status_code == 200
    assert amb.json()["data"]["status"] == "needs_clarification"

    # 2. Level 1 low-risk branding & colour -> immediate execution
    r1 = await client.post(
        "/api/v1/nlsa/command",
        headers=headers,
        json={"instruction": "Change AETHER's name to AETHER PRIME."},
    )
    assert r1.status_code == 200
    assert r1.json()["data"]["status"] == "executed"
    assert r1.json()["data"]["new_value"]["value"] == "AETHER PRIME"

    r1_v2 = await client.post(
        "/api/v1/nlsa/command",
        headers=headers,
        json={"instruction": "Rename AETHER to AETHER OMEGA."},
    )
    assert r1_v2.json()["data"]["new_value"]["value"] == "AETHER OMEGA"

    # Rollback app.name to AETHER PRIME
    rb = await client.post("/api/v1/nlsa/configs/rollback", headers=headers, json={"key": "app.name"})
    assert rb.status_code == 200
    assert rb.json()["data"]["value"]["value"] == "AETHER PRIME"

    # 3. Level 2 moderate-risk -> awaiting_approval -> approve
    r2 = await client.post(
        "/api/v1/nlsa/command",
        headers=headers,
        json={"instruction": "Switch the default AI provider to openai."},
    )
    assert r2.status_code == 200
    assert r2.json()["data"]["status"] == "awaiting_approval"
    req_id = r2.json()["data"]["request_id"]

    app_res = await client.post(f"/api/v1/nlsa/requests/{req_id}/approve", headers=headers)
    assert app_res.status_code == 200
    assert app_res.json()["data"]["status"] == "executed"

    # 4. Unsupported command -> 400
    bad = await client.post(
        "/api/v1/nlsa/command",
        headers=headers,
        json={"instruction": "Delete the entire production database."},
    )
    assert bad.status_code == 400

    # 5. Device registration
    dev = await client.post(
        "/api/v1/nlsa/devices",
        headers=headers,
        json={"device_name": "Workstation", "device_type": "desktop"},
    )
    assert dev.status_code == 201
