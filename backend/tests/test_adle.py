from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_adle_domain_learning_and_freshness(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={"email": "adle@aether.dev", "password": "strong-password-123", "full_name": "ADLE Owner"},
    )
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": "adle@aether.dev", "password": "strong-password-123"},
    )
    headers = {"Authorization": f"Bearer {login_res.json()['data']['access_token']}"}

    # TEST A: Recurring topic recognition
    d1 = await client.post("/api/v1/domains", headers=headers, json={"name": "Stock Market"})
    assert d1.status_code == 201
    assert d1.json()["data"]["stage"] == "newly_identified"

    d2 = await client.post("/api/v1/domains", headers=headers, json={"name": "Stock Market"})
    assert d2.json()["data"]["stage"] == "active_learning"
    domain_id = d2.json()["data"]["id"]

    # TEST B: Knowledge gap detection
    gaps_res = await client.post(f"/api/v1/domains/{domain_id}/gaps", headers=headers)
    assert gaps_res.status_code == 200
    assert len(gaps_res.json()["data"]) >= 3

    # TEST C-E: Acquire & retain concept with provenance
    old_date = (datetime.now(UTC) - timedelta(days=60)).isoformat()
    c_res = await client.post(
        f"/api/v1/domains/{domain_id}/concepts",
        headers=headers,
        json={
            "topic": "Fundamental Analysis",
            "title": "Financial Statements",
            "explanation": "Income statement, balance sheet, and cash flow statement.",
            "source_reference": "SEC Investor.gov",
            "retrieved_at": old_date,
        },
    )
    assert c_res.status_code == 201

    # TEST F: Freshness check flags 60-day-old concept
    fresh_res = await client.post(f"/api/v1/domains/{domain_id}/freshness", headers=headers)
    assert fresh_res.status_code == 200
    assert fresh_res.json()["data"]["flagged_outdated"] == 1

    concepts = (await client.get(f"/api/v1/domains/{domain_id}/concepts", headers=headers)).json()["data"]
    assert concepts[0]["is_outdated"] is True
