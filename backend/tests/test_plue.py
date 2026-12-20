import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_plue_end_to_end_learning_cycle(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={"email": "plue@aether.dev", "password": "strong-password-123", "full_name": "PLUE Owner"},
    )
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": "plue@aether.dev", "password": "strong-password-123"},
    )
    headers = {"Authorization": f"Bearer {login_res.json()['data']['access_token']}"}

    # 1. Hypothetical question is NOT treated as confirmed behaviour
    hypo_res = await client.post(
        "/api/v1/learning/observations",
        headers=headers,
        json={
            "source_type": "conversation",
            "domain": "decisions",
            "observation_kind": "hypothetical",
            "content": "What if I moved to another country next year?",
        },
    )
    assert hypo_res.status_code == 201
    assert hypo_res.json()["data"]["processing_status"] == "skipped_hypothetical"

    # 2. Repeated preference observations -> hypothesis + supporting evidence
    obs1 = await client.post(
        "/api/v1/learning/observations",
        headers=headers,
        json={
            "source_type": "conversation",
            "domain": "preferences",
            "observation_kind": "said",
            "content": "I prefer independent self-hosted tools.",
        },
    )
    assert obs1.status_code == 201
    assert obs1.json()["data"]["processing_status"] == "processed"

    # 3. Contradictory observation -> disputed hypothesis
    await client.post(
        "/api/v1/learning/observations",
        headers=headers,
        json={
            "source_type": "conversation",
            "domain": "preferences",
            "observation_kind": "said",
            "content": "Actually I changed my mind and prefer managed cloud instead.",
        },
    )

    hyps = (await client.get("/api/v1/learning/hypotheses", headers=headers)).json()["data"]
    assert len(hyps) == 1
    assert hyps[0]["status"] == "disputed"
    hyp_id = hyps[0]["id"]

    # Evidence links both observations
    ev = (await client.get(f"/api/v1/learning/hypotheses/{hyp_id}/evidence", headers=headers)).json()["data"]
    assert len(ev) == 2

    # 4. Owner confirms/corrects -> creates ProfileVersion v1
    rev = await client.post(
        f"/api/v1/learning/hypotheses/{hyp_id}/review",
        headers=headers,
        json={
            "status": "confirmed",
            "corrected_interpretation": "Prefers self-hosted core with managed cloud for edge.",
        },
    )
    assert rev.status_code == 200
    assert rev.json()["data"]["status"] == "confirmed"

    versions = (await client.get("/api/v1/learning/profile/versions", headers=headers)).json()["data"]
    assert len(versions) == 1
    assert versions[0]["version_number"] == 1

    # 5. Pause & resume learning
    assert (await client.post("/api/v1/learning/controls/pause", headers=headers)).status_code == 200
    paused_obs = await client.post(
        "/api/v1/learning/observations",
        headers=headers,
        json={"source_type": "journal", "domain": "goals", "content": "Ship v1."},
    )
    assert paused_obs.status_code == 409

    assert (await client.post("/api/v1/learning/controls/resume", headers=headers)).status_code == 200
    resumed_obs = await client.post(
        "/api/v1/learning/observations",
        headers=headers,
        json={"source_type": "journal", "domain": "goals", "content": "Ship v1."},
    )
    assert resumed_obs.status_code == 201
