import httpx

from app.ai_gateway.base import AIProvider, AIProviderError, AIResponse
from app.core.config import settings
from app.memory.embeddings import generate_embedding


class OllamaProvider(AIProvider):
    """Local Ollama REST adapter."""

    def __init__(self, base_url: str | None = None, default_model: str | None = None) -> None:
        self._base_url = (base_url or settings.OLLAMA_BASE_URL).rstrip("/")
        self._default_model = default_model or settings.OLLAMA_DEFAULT_MODEL

    @property
    def provider_name(self) -> str:
        return "ollama"

    async def generate(
        self,
        prompt: str,
        *,
        model: str | None = None,
        system_prompt: str | None = None,
        timeout_seconds: float = 30.0,
    ) -> AIResponse:
        target_model = model or self._default_model
        payload: dict = {"model": target_model, "prompt": prompt, "stream": False}
        if system_prompt:
            payload["system"] = system_prompt

        try:
            async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                res = await client.post(f"{self._base_url}/api/generate", json=payload)
        except httpx.TimeoutException as exc:
            raise AIProviderError("ollama", "TIMEOUT", "Ollama request timed out", retryable=True) from exc
        except httpx.HTTPError as exc:
            raise AIProviderError("ollama", "NETWORK_ERROR", str(exc), retryable=True) from exc

        if res.status_code >= 400:
            raise AIProviderError("ollama", "PROVIDER_ERROR", f"HTTP {res.status_code}", retryable=res.status_code >= 500)

        data = res.json()
        return AIResponse(
            content=data.get("response", ""),
            provider="ollama",
            model=target_model,
            usage={"eval_count": data.get("eval_count", 0)},
        )

    async def embed(self, text: str, *, timeout_seconds: float = 15.0) -> list[float]:
        return generate_embedding(text)

    async def health_check(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                res = await client.get(f"{self._base_url}/api/tags")
                return res.status_code == 200
        except httpx.HTTPError:
            return False
