import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_avie_voice_registry_upgrade_and_rollback(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={"email": "voice@aether.dev", "password": "strong-password-123", "full_name": "Voice Owner"},
    )
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": "voice@aether.dev", "password": "strong-password-123"},
    )
    headers = {"Authorization": f"Bearer {login_res.json()['data']['access_token']}"}

    # 1. Default active TTS is piper
    models = (await client.get("/api/v1/voice/models", headers=headers)).json()["data"]
    active_tts = [m for m in models if m["engine"] in {"piper", "kokoro"} and m["active"]]
    assert len(active_tts) == 1
    assert active_tts[0]["engine"] == "piper"

    # 2. Invalid checksum rejected
    bad_up = await client.post(
        "/api/v1/voice/models/upgrade",
        headers=headers,
        json={"model_id": "kokoro-82m-onnx", "sha256": "wrong-checksum"},
    )
    assert bad_up.status_code == 400

    # 3. Valid upgrade to Kokoro 82M
    good_up = await client.post(
        "/api/v1/voice/models/upgrade",
        headers=headers,
        json={"model_id": "kokoro-82m-onnx", "sha256": "approved-kokoro-82m-sha256"},
    )
    assert good_up.status_code == 200
    assert good_up.json()["data"]["engine"] == "kokoro"

    # 4. Synthesize with sentence-boundary chunking
    syn = await client.post(
        "/api/v1/voice/synthesize",
        headers=headers,
        json={"text": "Hello owner. System is operational. All engines nominal.", "speed": 1.0, "pitch": 1.0},
    )
    assert syn.status_code == 200
    assert syn.json()["data"]["engine"] == "kokoro"
    assert len(syn.json()["data"]["chunks"]) >= 1

    # 5. Rollback to Piper
    rb = await client.post("/api/v1/voice/models/rollback", headers=headers)
    assert rb.status_code == 200
    assert rb.json()["data"]["engine"] == "piper"
