import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_github_deployment_and_backup_workflow(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={"email": "ops@aether.dev", "password": "strong-password-123", "full_name": "Ops Owner"},
    )
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": "ops@aether.dev", "password": "strong-password-123"},
    )
    headers = {"Authorization": f"Bearer {login_res.json()['data']['access_token']}"}

    # Connect repo
    conn_res = await client.post(
        "/api/v1/github/connect",
        headers=headers,
        json={"repository": "owner/aether"},
    )
    assert conn_res.status_code == 200
    assert conn_res.json()["data"]["connected"] is True

    # Protected branch guard
    assert (
        await client.post("/api/v1/github/branches", headers=headers, json={"branch_name": "main"})
    ).status_code == 403

    # Feature branch + PR
    assert (
        await client.post("/api/v1/github/branches", headers=headers, json={"branch_name": "feat/sample-echo"})
    ).status_code == 200

    pr_res = await client.post(
        "/api/v1/github/pull-requests",
        headers=headers,
        json={
            "title": "Add Sample Echo",
            "description": "Sandbox-verified feature.",
            "source_branch": "feat/sample-echo",
            "changed_files": ["feature.py"],
            "test_report": {"passed": True},
        },
    )
    assert pr_res.status_code == 201

    # Unapproved or non-main deployment blocked
    assert (
        await client.post(
            "/api/v1/deployments/trigger",
            headers=headers,
            json={"service": "backend", "commit_sha": "abc123", "branch": "feat/sample-echo", "approved": True},
        )
    ).status_code == 403

    # Approved main deployment succeeds
    dep_res = await client.post(
        "/api/v1/deployments/trigger",
        headers=headers,
        json={"service": "frontend", "commit_sha": "abc123", "branch": "main", "approved": True},
    )
    assert dep_res.status_code == 201
    assert dep_res.json()["data"]["health_ok"] is True

    # Backup & restore validation
    bk_res = await client.post("/api/v1/backups", headers=headers)
    assert bk_res.status_code == 201
    bk_id = bk_res.json()["data"]["id"]

    val_res = await client.post(f"/api/v1/backups/{bk_id}/validate-restore", headers=headers)
    assert val_res.status_code == 200
    assert val_res.json()["data"]["restorable"] is True
