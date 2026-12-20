from base64 import b64decode
from io import BytesIO
from zipfile import ZipFile

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_controlled_self_development_workflow(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={"email": "dev@aether.dev", "password": "strong-password-123", "full_name": "Dev Owner"},
    )
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": "dev@aether.dev", "password": "strong-password-123"},
    )
    headers = {"Authorization": f"Bearer {login_res.json()['data']['access_token']}"}

    # 1. Propose
    prop_res = await client.post(
        "/api/v1/development/proposals",
        headers=headers,
        json={
            "feature_name": "Sample Echo Utility",
            "problem_statement": "Need a harmless sample feature for sandbox verification.",
            "purpose": "Demonstrate controlled self-development.",
            "expected_benefits": "Verifies isolated codegen and testing.",
            "implementation_plan": "Generate feature.py and test_feature.py in sandbox.",
            "files_likely_to_change": ["feature.py", "test_feature.py"],
            "test_plan": "Run pytest in isolated sandbox.",
            "risk_assessment": "Low; isolated directory.",
            "rollback_plan": "Delete sandbox directory.",
        },
    )
    assert prop_res.status_code == 201
    prop_id = prop_res.json()["data"]["id"]
    assert prop_res.json()["data"]["status"] == "awaiting_approval"

    # Cannot execute before approval
    pre_exec = await client.post(f"/api/v1/development/proposals/{prop_id}/execute", headers=headers)
    assert pre_exec.status_code == 400
    pre_download = await client.get(f"/api/v1/development/proposals/{prop_id}/scaffold", headers=headers)
    assert pre_download.status_code == 404

    # 2. Approve
    app_res = await client.post(
        f"/api/v1/development/proposals/{prop_id}/approve",
        headers=headers,
        json={"notes": "Approved for sandbox test."},
    )
    assert app_res.status_code == 200
    assert app_res.json()["data"]["status"] == "approved"

    # 3. Execute in sandbox (branch + codegen + pytest + review report)
    exec_res = await client.post(f"/api/v1/development/proposals/{prop_id}/execute", headers=headers)
    assert exec_res.status_code == 200
    job = exec_res.json()["data"]
    assert job["branch_name"] == "feat/sample-echo-utility"
    assert job["status"] == "ready_for_review"
    assert job["test_results"]["passed"] is True
    assert job["review_report"]["requires_human_review"] is True

    download = await client.get(f"/api/v1/development/proposals/{prop_id}/scaffold", headers=headers)
    assert download.status_code == 200
    with ZipFile(BytesIO(b64decode(download.json()["data"]["base64"]))) as archive:
        assert sorted(archive.namelist()) == ["feature.py", "test_feature.py"]
        assert archive.testzip() is None
