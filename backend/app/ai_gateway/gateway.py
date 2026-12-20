import json
import re
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from app.ai_gateway.base import AIProviderError, AIResponse, AITaskType
from app.ai_gateway.registry import AIGatewayRegistry, ai_registry
from app.core.logging import logger

T = TypeVar("T", bound=BaseModel)


def _repair_json_text(raw: str) -> str:
    """Attempt controlled repair of common LLM JSON formatting issues (e.g. markdown fences)."""
    cleaned = raw.strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()
    return cleaned


class AIGateway:
    """Central AI gateway enforcing routing, retries, timeouts, and structured validation."""

    def __init__(self, registry: AIGatewayRegistry | None = None, max_retries: int = 2) -> None:
        self.registry = registry or ai_registry
        self.max_retries = max_retries

    async def generate(
        self,
        task: AITaskType,
        prompt: str,
        *,
        system_prompt: str | None = None,
        timeout_seconds: float = 30.0,
        provider_override: str | None = None,
    ) -> AIResponse:
        provider_name, model = self.registry.get_task_route(task)
        if provider_override and provider_override != provider_name:
            provider_name, model = provider_override, None
        provider = self.registry.get_provider(provider_name)

        last_exc: AIProviderError | None = None
        for attempt in range(self.max_retries + 1):
            try:
                response = await provider.generate(
                    prompt,
                    model=model,
                    system_prompt=system_prompt,
                    timeout_seconds=timeout_seconds,
                )
                self.registry.record_success(provider_name)
                logger.info("AI task=%s provider=%s model=%s attempt=%d", task.value, provider_name, response.model, attempt + 1)
                return response
            except AIProviderError as exc:
                last_exc = exc
                self.registry.record_error(provider_name, exc.code)
                logger.warning("AI error task=%s provider=%s code=%s attempt=%d", task.value, provider_name, exc.code, attempt + 1)
                if not exc.retryable or attempt >= self.max_retries:
                    raise

        assert last_exc is not None
        raise last_exc

    async def generate_structured(
        self,
        task: AITaskType,
        prompt: str,
        schema: type[T],
        *,
        system_prompt: str | None = None,
        timeout_seconds: float = 30.0,
        provider_override: str | None = None,
    ) -> T:
        response = await self.generate(
            task,
            prompt,
            system_prompt=system_prompt,
            timeout_seconds=timeout_seconds,
            provider_override=provider_override,
        )
        repaired = _repair_json_text(response.content)
        try:
            data = json.loads(repaired)
            return schema.model_validate(data)
        except (json.JSONDecodeError, ValidationError) as exc:
            logger.warning("Structured AI output validation failed: %s", str(exc))
            raise AIProviderError(
                response.provider,
                "INVALID_STRUCTURED_OUTPUT",
                f"Output failed schema validation: {exc}",
                retryable=False,
            ) from exc
