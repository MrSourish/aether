import json
from uuid import UUID, uuid4

import pytest
from conftest import AetherTestClient
from httpx import Response

from app.ai_gateway.base import AIResponse
from app.api.v1 import assistant, github_deploy, voice
from app.core.config import settings
from app.core.exceptions import AetherError


@pytest.mark.asyncio
async def test_wake_voice_uses_the_signed_in_accounts_enrollment(
    client: AetherTestClient, monkeypatch: pytest.MonkeyPatch
):
    speaker = await account(client)
    stranger = await account(client)
    profile = [[1.0, 0.0], [0.95, 0.05]]
    monkeypatch.setattr(voice, "voice_available", lambda: True)
    monkeypatch.setattr(voice, "enroll_samples", lambda first, second: profile)
    monkeypatch.setattr(
        voice, "is_short_wake_candidate", lambda audio, phrase: audio == b"short_wake"
    )
    monkeypatch.setattr(voice, "prepare_voice", lambda vectors: None)
    monkeypatch.setattr(
        voice,
        "transcribe_if_verified",
        lambda audio, vectors, phrase: (
            f"{phrase}, show the model" if vectors == profile and audio == b"owner" else None
        ),
    )
    path = "/api/v1/voice/wake"
    files = {"first": ("one.wav", b"first"), "second": ("two.wav", b"second")}
    rejected = await client.post(
        f"{path}/enroll", headers=speaker, data={"password": "wrong"}, files=files
    )
    assert rejected.status_code == 401
    enrolled = await client.post(
        f"{path}/enroll",
        headers=speaker,
        data={"password": "temporary-test-password"},
        files=files,
    )
    assert enrolled.json()["data"]["enrolled"]
    assert (await client.post(f"{path}/prepare", headers=speaker)).json()["data"]["ready"]
    assert (await client.post(f"{path}/prepare", headers=stranger)).status_code == 403
    await client.patch(path, headers=speaker, json={"phrase": "Computer listen"})
    assert (await client.get(path, headers=speaker)).json()["data"]["phrase"] == "Computer listen"
    assert not (await client.get(path, headers=stranger)).json()["data"]["enrolled"]

    async def utterance(headers, audio):
        return await client.post(
            f"{path}/utterance", headers=headers, files={"audio": ("voice.wav", audio)}
        )

    assert (await utterance(stranger, b"owner")).status_code == 403
    assert (await utterance(speaker, b"visitor")).json()["data"] == {
        "text": None,
        "stage": "speaker_mismatch",
    }
    assert (await utterance(speaker, b"short_wake")).json()["data"] == {
        "text": None,
        "stage": "wake_candidate",
    }
    assert (await utterance(speaker, b"owner")).json()["data"] == {
        "text": "Computer listen, show the model",
        "stage": "matched",
    }
    upgraded = {"version": 2, "eres2net": profile, "wespeaker": profile}

    def build(first, second, third, check):
        if check != b"approved":
            raise AetherError("VOICE_CHECK_MISMATCH", "Separate recording did not match.", 422)
        return upgraded

    monkeypatch.setattr(voice, "build_voice_profile", build)
    monkeypatch.setattr(
        voice,
        "check_voice",
        lambda audio, vectors: {
            "matched": vectors == upgraded and audio == b"owner",
            "text": "Which model are you using?" if audio == b"owner" else None,
        },
    )
    replacements = {**files, "third": ("three.wav", b"third")}
    password = {"password": "temporary-test-password"}
    failed = await client.post(
        f"{path}/enroll",
        headers=speaker,
        data=password,
        files={**replacements, "check": ("test.wav", b"visitor")},
    )
    assert failed.status_code == 422
    assert (await client.get(path, headers=speaker)).json()["data"]["profile_version"] == 1
    saved = await client.post(
        f"{path}/enroll",
        headers=speaker,
        data=password,
        files={**replacements, "check": ("test.wav", b"approved")},
    )
    assert saved.json()["data"]["profile_version"] == 2
    assert (await client.get(path, headers=speaker)).json()["data"]["profile_version"] == 2
    check_file = {"audio": ("test.wav", b"owner")}
    assert (
        await client.post(f"{path}/check", headers=stranger, files=check_file)
    ).status_code == 403
    assert (await client.post(f"{path}/check", headers=speaker, files=check_file)).json()["data"][
        "matched"
    ]
    await client.delete(f"{path}/enroll", headers=speaker)
    assert (await utterance(speaker, b"owner")).status_code == 403


async def account(client: AetherTestClient) -> dict[str, str]:
    username = f"{uuid4().hex[:12]}"
    password = "temporary-test-password"
    registered = await client.seed_user(
        json={"username": username, "password": password, "full_name": "Test User"},
    )
    assert registered.is_active
    login = await client.post("/api/v1/auth/login", json={"username": username, "password": password})
    return {"Authorization": f"Bearer {login.json()['data']['access_token']}"}


@pytest.mark.asyncio
async def test_assistant_scopes_notes_and_history(
    client: AetherTestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    alice, bob = await account(client), await account(client)
    contexts = []

    async def answer(task, prompt, **kwargs):
        contexts.append(json.loads(prompt)["context"])
        return AIResponse(content="Draft ready.", provider="ollama", model="test")

    monkeypatch.setattr(assistant.gateway, "generate", answer)
    for headers, domain, category, title in (
        (alice, "personal", "plans", "Private travel"),
        (alice, "professional", "marketing", "Allowed campaign"),
        (alice, "professional", "finance", "Restricted accounts"),
        (bob, "professional", "marketing", "Other user campaign"),
    ):
        saved = await client.post(
            "/api/v1/knowledge/entries",
            headers=headers,
            json={
                "domain": domain,
                "category": category,
                "title": title,
                "content": title,
            },
        )
        assert saved.status_code == 201

    created = await client.post(
        "/api/v1/sub-bots",
        headers=alice,
        json={
            "name": "Campaign agent",
            "purpose": "Draft campaign plans",
            "allowed_domains": ["professional"],
            "allowed_categories": ["marketing"],
        },
    )
    bot = created.json()["data"]["id"]
    payload = {"domain": "professional", "bot_id": bot, "prompt": "Draft my campaign."}
    response = await client.post("/api/v1/assistant/chat", headers=alice, json=payload)
    assert response.status_code == 200
    assert response.json()["data"]["answer"] == "Draft ready."
    assert [row["title"] for row in contexts[0]["notes"]] == ["Allowed campaign"]
    assert "personalization" not in contexts[0]
    assert (
        await client.post("/api/v1/assistant/chat", headers=bob, json=payload)
    ).status_code == 404
    assert (
        await client.post(
            "/api/v1/assistant/chat",
            headers=alice,
            json={**payload, "domain": "personal"},
        )
    ).status_code == 403

    path = "/api/v1/assistant/history"
    history = await client.get(
        path, headers=alice, params={"domain": "professional", "bot_id": bot}
    )
    assert len(history.json()["data"]) == 1
    assert (await client.get(path, headers=alice, params={"domain": "professional"})).json()[
        "data"
    ] == []
    assert (
        await client.get(path, headers=bob, params={"domain": "professional", "bot_id": bot})
    ).status_code == 404
    assert (
        await client.delete(path, headers=alice, params={"domain": "professional", "bot_id": bot})
    ).status_code == 200
    assert (
        await client.get(
            path,
            headers=alice,
            params={"domain": "professional", "bot_id": bot},
        )
    ).json()["data"] == []


@pytest.mark.asyncio
async def test_passkey_challenge_is_single_use_and_voice_fails_closed(client: AetherTestClient) -> None:
    options = await client.post("/api/v1/auth/passkeys/login/options")
    assert options.status_code == 200
    ceremony = options.json()["data"]
    assert ceremony["options"]["userVerification"] == "required"
    payload = {"ceremony_id": ceremony["ceremony_id"], "credential": {}}
    url = "/api/v1/auth/passkeys/login/verify"
    assert (await client.post(url, json=payload)).status_code == 401
    assert (await client.post(url, json=payload)).status_code == 400
    headers = await account(client)
    assert (await client.post("/api/v1/voice/verify-speaker", headers=headers)).status_code == 501


@pytest.mark.asyncio
async def test_github_publisher_requires_the_designated_account_and_approval(
    client: AetherTestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    publisher, other = await account(client), await account(client)
    user = await client.get("/api/v1/auth/me", headers=publisher)
    monkeypatch.setattr(settings, "AETHER_GITHUB_PUBLISHER_ID", UUID(user.json()["data"]["id"]))
    monkeypatch.setattr(settings, "AETHER_GITHUB_REPOSITORY", "example/aether")
    monkeypatch.setattr(settings, "GITHUB_TOKEN", "mocked-token")
    requests = []

    async def mock_post(self, url, **kwargs):
        requests.append((url, kwargs["json"]))
        return Response(201, json={"number": 42})

    monkeypatch.setattr(github_deploy.httpx.AsyncClient, "post", mock_post)
    path = "/api/v1/github/publisher/draft"
    draft = {
        "repository": "example/aether",
        "head": "feature/report",
        "base": "main",
        "title": "Draft report",
    }
    # Use the ASGI client's general request method while its class's GitHub POST is mocked.
    assert (await client.request("POST", path, headers=publisher, json=draft)).status_code == 403
    assert (
        await client.request("POST", path, headers=other, json={**draft, "approved": True})
    ).status_code == 403
    assert requests == []
    result = await client.request("POST", path, headers=publisher, json={**draft, "approved": True})
    assert result.status_code == 201
    assert requests == [
        (
            "https://api.github.com/repos/example/aether/pulls",
            {
                "head": "feature/report",
                "base": "main",
                "title": "Draft report",
                "body": "",
                "draft": True,
            },
        )
    ]
