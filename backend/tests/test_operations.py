from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import httpx
import pytest
from conftest import AetherTestClient

from app.api.v1 import operations
from app.core.config import settings


async def login(client: AetherTestClient) -> dict[str, str]:
    credentials = {
        "email": f"{uuid4().hex[:12]}@example.com",
        "password": "operations-test-password",
    }
    registered = await client.seed_user(
        json={**credentials, "full_name": "Test Operator"}
    )
    assert registered.is_active
    response = await client.post("/api/v1/auth/login", json=credentials)
    return {"Authorization": f"Bearer {response.json()['data']['access_token']}"}


@pytest.mark.asyncio
async def test_routines_advance_once_and_workspaces_are_private(client: AetherTestClient) -> None:
    headers, stranger = await login(client), await login(client)
    path = "/api/v1/operations/items"
    due = datetime.now(UTC) - timedelta(days=5)
    created = await client.post(
        path,
        headers=headers,
        json={
            "domain": "personal",
            "kind": "routine",
            "title": "Review notes",
            "recurrence_days": 1,
            "due_at": due.isoformat(),
        },
    )
    assert created.status_code == 201
    item = created.json()["data"]
    brief = await client.get(
        "/api/v1/operations/briefing", headers=headers, params={"domain": "personal"}
    )
    assert brief.json()["data"] == {"open": 1, "due": 1, "due_titles": ["Review notes"]}
    assert (await client.get(path, headers=headers, params={"domain": "professional"})).json()[
        "data"
    ] == []
    assert (await client.get(path, headers=stranger, params={"domain": "personal"})).json()[
        "data"
    ] == []
    complete = {"action": "complete", "expected_completions": 0, "expected_status": "open"}
    url = f"{path}/{item['id']}"
    assert (await client.patch(url, headers=stranger, json=complete)).status_code == 404
    result = (await client.patch(url, headers=headers, json=complete)).json()["data"]
    assert result["completions"] == 1 and result["status"] == "open"
    assert datetime.fromisoformat(result["due_at"]) > datetime.now(UTC)
    assert (await client.patch(url, headers=headers, json=complete)).status_code == 409


@pytest.mark.asyncio
async def test_market_import_and_account_preferences(client: AetherTestClient) -> None:
    headers, stranger = await login(client), await login(client)
    path = "/api/v1/operations/markets"
    watched = await client.post(path, headers=headers, json={"symbol": "test.bse"})
    assert watched.status_code == 201
    market = watched.json()["data"]
    assert market["symbol"] == "TEST.BSE"
    prices = f"{path}/{market['id']}/prices"
    invalid = await client.put(prices, headers=headers, json={"csv": "date,close\n2026-12-01,NaN"})
    assert invalid.status_code == 422
    valid = await client.put(
        prices, headers=headers, json={"csv": "date,close\n2026-12-02,102.50\n2026-12-01,100"}
    )
    assert valid.json()["data"]["latest"] == {"date": "2026-12-02", "close": "102.50"}
    assert (await client.get(f"{path}/{market['id']}", headers=stranger)).status_code == 404
    preferences = "/api/v1/operations/preferences"
    payload = {
        "name": "Aether Home",
        "voice_language": "hi-IN",
        "voice_gender": "female",
        "default_workspace": "professional",
    }
    assert (await client.put(preferences, headers=headers, json=payload)).status_code == 200
    assert (await client.get(preferences, headers=headers)).json()["data"] == payload
    assert (await client.get(preferences, headers=stranger)).json()["data"]["name"] == "Aether"


@pytest.mark.asyncio
async def test_learning_concept_requires_domain_ownership(client: AetherTestClient) -> None:
    owner, stranger = await login(client), await login(client)
    domain = await client.post(
        "/api/v1/domains", headers=owner, json={"name": "Software Development"}
    )
    path = f"/api/v1/domains/{domain.json()['data']['id']}"
    payload = {"title": "Testing & QA", "topic": "Engineering", "explanation": "Run the suite."}
    assert (
        await client.post(path + "/concepts", headers=stranger, json=payload)
    ).status_code == 404
    assert (await client.post(path + "/concepts", headers=owner, json=payload)).status_code == 201
    first = (await client.post(path + "/gaps", headers=owner)).json()["data"]
    second = (await client.post(path + "/gaps", headers=owner)).json()["data"]
    assert {item["id"] for item in first} == {item["id"] for item in second}


@pytest.mark.asyncio
async def test_only_designated_account_can_set_allowlisted_light(
    client: AetherTestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    operator, stranger = await login(client), await login(client)
    who = (await client.get("/api/v1/auth/me", headers=operator)).json()["data"]
    monkeypatch.setattr(settings, "AETHER_HOME_OPERATOR_ID", UUID(who["id"]))
    monkeypatch.setattr(settings, "AETHER_HOME_URL", "https://home.example")
    monkeypatch.setattr(settings, "AETHER_HOME_TOKEN", "mock")
    monkeypatch.setattr(settings, "AETHER_HOME_LIGHTS", "light.office,lock.front_door")
    requests = []

    def bridge(request: httpx.Request) -> httpx.Response:
        requests.append((request.method, request.url.path))
        if request.method == "POST":
            return httpx.Response(200, json=[])
        return httpx.Response(200, json={"state": "on", "attributes": {"friendly_name": "Office"}})

    monkeypatch.setattr(
        operations,
        "gadget_client",
        lambda base: httpx.AsyncClient(
            base_url=base,
            transport=httpx.MockTransport(bridge),
        ),
    )
    path = "/api/v1/operations/gadgets"
    assert (await client.get(path, headers=stranger)).json()["data"]["configured"] is False
    assert (
        await client.post(path + "/light.office", headers=stranger, json={"state": "on"})
    ).status_code == 403
    assert (
        await client.post(path + "/lock.front_door", headers=operator, json={"state": "on"})
    ).status_code == 403
    assert not requests
    result = await client.post(path + "/light.office", headers=operator, json={"state": "on"})
    assert result.json()["data"]["state"] == "on"
    assert requests == [
        ("POST", "/api/services/light/turn_on"),
        ("GET", "/api/states/light.office"),
    ]
