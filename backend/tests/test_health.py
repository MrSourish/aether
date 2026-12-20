from httpx import AsyncClient
import pytest


@pytest.mark.asyncio
async def test_health_check(client: AsyncClient) -> None:
    response = await client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.headers["X-Robots-Tag"] == "noindex, nofollow"
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["data"]["service"] == "AETHER"
    assert payload["data"]["database"] == "connected"
