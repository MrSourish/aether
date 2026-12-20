import httpx

from app.ai_gateway.base import AIProvider, AIProviderError, AIResponse
from app.core.config import settings
from app.memory.embeddings import generate_embedding


class GeminiProvider(AIProvider):
    """Google Gemini REST adapter."""

    def __init__(self, api_key: str | None = None, default_model: str | None = None) -> None:
        self._api_key = api_key or settings.GEMINI_API_KEY
        self._default_model = default_model or settings.GEMINI_DEFAULT_MODEL

    @property
    def provider_name(self) -> str:
        return "gemini"

    async def generate(
        self,
        prompt: str,
        *,
        model: str | None = None,
        system_prompt: str | None = None,
        timeout_seconds: float = 30.0,
    ) -> AIResponse:
        if not self._api_key:
            raise AIProviderError("gemini", "MISSING_API_KEY", "GEMINI_API_KEY is not configured", retryable=False)

        target_model = model or self._default_model
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{target_model}:generateContent"
        payload: dict = {"contents": [{"parts": [{"text": prompt}]}]}
        if system_prompt:
            payload["systemInstruction"] = {"parts": [{"text": system_prompt}]}

        try:
            async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                res = await client.post(url, params={"key": self._api_key}, json=payload)
        except httpx.TimeoutException as exc:
            raise AIProviderError("gemini", "TIMEOUT", "Gemini request timed out", retryable=True) from exc
        except httpx.HTTPError as exc:
            raise AIProviderError("gemini", "NETWORK_ERROR", str(exc), retryable=True) from exc

        if res.status_code == 429:
            raise AIProviderError("gemini", "RATE_LIMITED", "Gemini rate limit exceeded", retryable=True)
        if res.status_code >= 400:
            raise AIProviderError("gemini", "PROVIDER_ERROR", f"HTTP {res.status_code}", retryable=res.status_code >= 500)

        data = res.json()
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        usage = data.get("usageMetadata", {})
        return AIResponse(content=text, provider="gemini", model=target_model, usage=usage)

    async def embed(self, text: str, *, timeout_seconds: float = 15.0) -> list[float]:
        return generate_embedding(text)

    async def health_check(self) -> bool:
        return bool(self._api_key)
