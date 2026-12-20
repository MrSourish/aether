import io
import json
import zipfile

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_training_export_bundle_and_download(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={"email": "train@aether.dev", "password": "strong-password-123", "full_name": "Train Owner"},
    )
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": "train@aether.dev", "password": "strong-password-123"},
    )
    headers = {"Authorization": f"Bearer {login_res.json()['data']['access_token']}"}

    # Explicit (confirmed) record -> included
    await client.post(
        "/api/v1/intelligence/records",
        headers=headers,
        json={
            "category": "goals",
            "subcategory": "long_term_goals",
            "title": "Portable Personal AI",
            "description": "Transfer personal intelligence across future AI models.",
            "confidence_score": 0.95,
            "classification": "explicit",
        },
    )

    # Inferred (pending_verification) record -> excluded by quality control
    await client.post(
        "/api/v1/intelligence/records",
        headers=headers,
        json={
            "category": "preferences",
            "subcategory": "lifestyle",
            "title": "Unverified Guess",
            "description": "Should not be exported.",
            "confidence_score": 0.5,
            "classification": "inferred",
        },
    )

    exp_res = await client.post(
        "/api/v1/training/exports",
        headers=headers,
        json={"min_confidence": 0.6, "version_label": "v1.0.0-test"},
    )
    assert exp_res.status_code == 201
    job_id = exp_res.json()["data"]["id"]
    stats = exp_res.json()["data"]["metadata_json"]["statistics"]
    assert stats["approved_intelligence_count"] == 1
    assert stats["excluded_intelligence_count"] == 1

    # Download & inspect ZIP
    dl_res = await client.get(f"/api/v1/training/exports/{job_id}/download", headers=headers)
    assert dl_res.status_code == 200

    with zipfile.ZipFile(io.BytesIO(dl_res.content), "r") as zf:
        names = set(zf.namelist())
        assert "manifest.json" in names
        assert "goals.json" in names
        assert "training_examples.jsonl" in names
        assert "evaluation_examples.jsonl" in names

        manifest = json.loads(zf.read("manifest.json"))
        assert manifest["version"] == "v1.0.0-test"
        assert manifest["provider_independent"] is True
