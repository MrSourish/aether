import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_ppife_end_to_end_workflows(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={"email": "ppife@aether.dev", "password": "strong-password-123", "full_name": "PPIFE Owner"},
    )
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": "ppife@aether.dev", "password": "strong-password-123"},
    )
    headers = {"Authorization": f"Bearer {login_res.json()['data']['access_token']}"}

    # Seed PLUE preference for choice prediction
    await client.post(
        "/api/v1/learning/observations",
        headers=headers,
        json={
            "source_type": "conversation",
            "domain": "preferences",
            "content": "I prefer self-hosted VPS hosting for full control.",
        },
    )

    # TEST A: Choice prediction
    choice_res = await client.post(
        "/api/v1/predictions/choice",
        headers=headers,
        json={
            "description": "Select hosting provider",
            "options": ["Managed PaaS", "Self-hosted VPS"],
        },
    )
    assert choice_res.status_code == 201
    pred_id = choice_res.json()["data"]["id"]
    assert choice_res.json()["data"]["predicted_outcome"] == "Self-hosted VPS"

    # TEST B: Need anticipation
    needs_res = await client.post(
        "/api/v1/predictions/needs",
        headers=headers,
        json={"project_name": "ShopAether", "project_type": "ecommerce"},
    )
    assert needs_res.status_code == 201
    assert len(needs_res.json()["data"]) >= 3

    # TEST C: Financial forecast with scenarios
    fin_res = await client.post(
        "/api/v1/predictions/financial",
        headers=headers,
        json={"historical_income": [5000, 5200], "historical_expenses": [3000, 3100], "periods": 3},
    )
    assert fin_res.status_code == 200
    fin = fin_res.json()["data"]
    assert fin["is_estimate"] is True
    assert fin["optimistic_net"] > fin["base_case_net"] > fin["conservative_net"]

    # TEST D: Goal prediction
    goal_res = await client.post(
        "/api/v1/predictions/goal",
        headers=headers,
        json={"goal_title": "Launch AETHER", "completed_milestones": 4, "total_milestones": 5},
    )
    assert goal_res.status_code == 201
    assert goal_res.json()["data"]["predicted_outcome"] == "on_track"

    # TEST E: Risk detection
    risk_res = await client.post(
        "/api/v1/predictions/risks",
        headers=headers,
        json={"project_name": "ShopAether", "delayed_dependencies": ["Payment Gateway"]},
    )
    assert risk_res.status_code == 200
    assert len(risk_res.json()["data"]) == 1

    # TEST F: Record outcome & evaluate without mutating original predicted_outcome
    out_res = await client.post(
        f"/api/v1/predictions/{pred_id}/outcome",
        headers=headers,
        json={"actual_outcome": "Self-hosted VPS"},
    )
    assert out_res.status_code == 200
    assert out_res.json()["data"]["predicted_outcome"] == "Self-hosted VPS"
    assert out_res.json()["data"]["actual_outcome"] == "Self-hosted VPS"
    assert out_res.json()["data"]["evaluation_score"] is not None
