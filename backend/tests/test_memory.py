import pytest
from httpx import AsyncClient


async def _auth_headers(client: AsyncClient) -> dict[str, str]:
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "mem@aether.dev",
            "password": "strong-password-123",
            "full_name": "Memory Owner",
        },
    )
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": "mem@aether.dev", "password": "strong-password-123"},
    )
    token = login_res.json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_memory_capture_retrieve_and_manage(client: AsyncClient) -> None:
    headers = await _auth_headers(client)

    # Capture
    cap_res = await client.post(
        "/api/v1/memory/capture",
        headers=headers,
        json={
            "source_type": "conversation",
            "source_ref": "conv-001",
            "raw_content": "I prefer Python and FastAPI for backend architecture. My goal is to ship AETHER.",
            "importance": 0.9,
        },
    )
    assert cap_res.status_code == 201
    assert cap_res.json()["data"]["stored_count"] == 2
    mem_id = cap_res.json()["data"]["memories"][0]["id"]

    # Duplicate capture is skipped
    dup_res = await client.post(
        "/api/v1/memory/capture",
        headers=headers,
        json={
            "source_type": "conversation",
            "raw_content": "I prefer Python and FastAPI for backend architecture.",
        },
    )
    assert dup_res.status_code == 201
    assert dup_res.json()["data"]["duplicates_skipped"] == 1

    # Semantic retrieval with limit
    ret_res = await client.post(
        "/api/v1/memory/retrieve",
        headers=headers,
        json={"query": "Python FastAPI backend", "limit": 1},
    )
    assert ret_res.status_code == 200
    assert len(ret_res.json()["data"]["results"]) == 1
    assert "Python" in ret_res.json()["data"]["results"][0]["memory"]["content"]

    # Link & unlink
    link_res = await client.post(
        f"/api/v1/memory/items/{mem_id}/links",
        headers=headers,
        json={"target_type": "goal", "target_id": "goal-aether", "relation_label": "supports"},
    )
    assert link_res.status_code == 201
    link_id = link_res.json()["data"]["id"]
    assert (await client.delete(f"/api/v1/memory/links/{link_id}", headers=headers)).status_code == 200

    # Archive & restore
    assert (await client.post(f"/api/v1/memory/items/{mem_id}/archive", headers=headers)).status_code == 200
    assert (await client.post(f"/api/v1/memory/items/{mem_id}/restore", headers=headers)).status_code == 200

    # Consolidate & Export
    cons_res = await client.post("/api/v1/memory/consolidate", headers=headers)
    assert cons_res.status_code == 200

    exp_res = await client.get("/api/v1/memory/export", headers=headers)
    assert exp_res.status_code == 200
    assert len(exp_res.json()["data"]) == 2
