import pytest
from httpx import AsyncClient
from pydantic import BaseModel

from app.ai_gateway.base import AIProvider, AIProviderError, AIResponse, AITaskType
from app.ai_gateway.gateway import AIGateway
from app.ai_gateway.registry import AIGatewayRegistry


class ExtractedFactSchema(BaseModel):
    category: str
    title: str
    confidence: float


class MockProvider(AIProvider):
    def __init__(self, name: str, responses: list[str | Exception]) -> None:
        self._name = name
        self._responses = list(responses)
        self.calls = 0

    @property
    def provider_name(self) -> str:
        return self._name

    async def generate(self, prompt: str, *, model=None, system_prompt=None, timeout_seconds=30.0) -> AIResponse:
        self.calls += 1
        item = self._responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return AIResponse(content=item, provider=self._name, model=model or "mock-1")

    async def embed(self, text: str, *, timeout_seconds=15.0) -> list[float]:
        return [0.1] * 64

    async def health_check(self) -> bool:
        return True


@pytest.mark.asyncio
async def test_gateway_routing_retries_and_structured_repair() -> None:
    reg = AIGatewayRegistry()
    # First call times out (retryable), second returns fenced JSON (repaired)
    mock = MockProvider(
        "mock_ai",
        [
            AIProviderError("mock_ai", "TIMEOUT", "Timed out", retryable=True),
            '```json\n{"category": "preferences", "title": "Dark mode", "confidence": 0.9}\n```',
        ],
    )
    reg.register_provider(mock)
    reg.set_task_route(AITaskType.EXTRACTION, "mock_ai", "mock-fast")

    gw = AIGateway(registry=reg, max_retries=2)
    result = await gw.generate_structured(AITaskType.EXTRACTION, "Extract preference", ExtractedFactSchema)
    assert result.category == "preferences"
    assert result.title == "Dark mode"
    assert mock.calls == 2


@pytest.mark.asyncio
async def test_gateway_rejects_malformed_structured_output() -> None:
    reg = AIGatewayRegistry()
    reg.register_provider(MockProvider("bad_ai", ["not valid json at all"]))
    reg.set_task_route(AITaskType.CLASSIFICATION, "bad_ai")

    gw = AIGateway(registry=reg, max_retries=0)
    with pytest.raises(AIProviderError) as exc:
        await gw.generate_structured(AITaskType.CLASSIFICATION, "Classify", ExtractedFactSchema)
    assert exc.value.code == "INVALID_STRUCTURED_OUTPUT"


@pytest.mark.asyncio
async def test_ai_gateway_api_endpoints(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={"email": "ai@aether.dev", "password": "strong-password-123", "full_name": "AI Owner"},
    )
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": "ai@aether.dev", "password": "strong-password-123"},
    )
    headers = {"Authorization": f"Bearer {login_res.json()['data']['access_token']}"}

    providers_res = await client.get("/api/v1/ai/providers", headers=headers)
    assert providers_res.status_code == 200
    assert "gemini" in providers_res.json()["data"]
    assert "ollama" in providers_res.json()["data"]

    route_res = await client.post(
        "/api/v1/ai/routing",
        headers=headers,
        json={"task": "summarisation", "provider_name": "ollama", "model": "llama3.1"},
    )
    assert route_res.status_code == 200

    ctx_res = await client.post(
        "/api/v1/ai/context",
        headers=headers,
        json={"query": "architecture", "memory_limit": 3, "intelligence_limit": 3},
    )
    assert ctx_res.status_code == 200
    assert "memories" in ctx_res.json()["data"]
    assert "intelligence" in ctx_res.json()["data"]
