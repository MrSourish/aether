import pytest
from httpx import AsyncClient


async def _auth_headers(client: AsyncClient) -> dict[str, str]:
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "intel@aether.dev",
            "password": "strong-password-123",
            "full_name": "Intel Owner",
        },
    )
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": "intel@aether.dev", "password": "strong-password-123"},
    )
    token = login_res.json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_intelligence_crud_history_and_verification(client: AsyncClient) -> None:
    headers = await _auth_headers(client)

    # Create
    create_res = await client.post(
        "/api/v1/intelligence/records",
        headers=headers,
        json={
            "category": "goals",
            "subcategory": "short_term_goals",
            "title": "Build AETHER Part 2",
            "description": "Complete the Personal Intelligence Engine.",
            "supporting_evidence": "Direct owner specification.",
            "confidence_score": 0.95,
            "classification": "explicit",
        },
    )
    assert create_res.status_code == 201
    record_id = create_res.json()["data"]["id"]

    # Search & filter
    list_res = await client.get(
        "/api/v1/intelligence/records?category=goals&q=AETHER",
        headers=headers,
    )
    assert list_res.status_code == 200
    assert len(list_res.json()["data"]) == 1

    # Update
    patch_res = await client.patch(
        f"/api/v1/intelligence/records/{record_id}",
        headers=headers,
        json={"description": "Complete Part 2 with full tests.", "reason": "Clarified scope"},
    )
    assert patch_res.status_code == 200

    # Verify
    verify_res = await client.post(
        f"/api/v1/intelligence/records/{record_id}/verify",
        headers=headers,
        json={"verification_status": "confirmed", "reason": "Owner confirmed"},
    )
    assert verify_res.status_code == 200
    assert verify_res.json()["data"]["verification_status"] == "confirmed"

    # History preserves all changes
    hist_res = await client.get(f"/api/v1/intelligence/records/{record_id}/history", headers=headers)
    assert hist_res.status_code == 200
    assert len(hist_res.json()["data"]) >= 3


@pytest.mark.asyncio
async def test_extraction_contradiction_and_analytics(client: AsyncClient) -> None:
    headers = await _auth_headers(client)

    # Extract initial preference
    ext1 = await client.post(
        "/api/v1/intelligence/extract",
        headers=headers,
        json={
            "source_type": "journal",
            "raw_content": "I prefer working alone on deep architecture tasks. I plan to build a personal AI.",
        },
    )
    assert ext1.status_code == 201
    assert ext1.json()["data"]["extracted_count"] == 2

    # Duplicate extraction is skipped
    ext_dup = await client.post(
        "/api/v1/intelligence/extract",
        headers=headers,
        json={
            "source_type": "journal",
            "raw_content": "I prefer working alone on deep architecture tasks.",
        },
    )
    assert ext_dup.status_code == 201
    assert ext_dup.json()["data"]["duplicates_skipped"] == 1

    # Contradicting evidence triggers contradiction without overwriting
    ext2 = await client.post(
        "/api/v1/intelligence/extract",
        headers=headers,
        json={
            "source_type": "meeting_notes",
            "raw_content": "I prefer collaborative work with a small team.",
        },
    )
    assert ext2.status_code == 201
    assert ext2.json()["data"]["contradictions_detected"] == 1

    contradictions = await client.get("/api/v1/intelligence/contradictions?status=open", headers=headers)
    assert contradictions.status_code == 200
    assert len(contradictions.json()["data"]) == 1
    c_id = contradictions.json()["data"][0]["id"]

    # Resolve contradiction
    res = await client.post(
        f"/api/v1/intelligence/contradictions/{c_id}/resolve",
        headers=headers,
        json={"status": "resolved_both_contextual", "resolution_notes": "Solo for deep work, team for reviews."},
    )
    assert res.status_code == 200
    assert res.json()["data"]["status"] == "resolved_both_contextual"

    # Analytics summary
    analytics = await client.get("/api/v1/intelligence/analytics/summary", headers=headers)
    assert analytics.status_code == 200
    data = analytics.json()["data"]
    assert data["total_records"] >= 3
    assert data["active_goals_count"] >= 1
    assert data["open_contradictions_count"] == 0
