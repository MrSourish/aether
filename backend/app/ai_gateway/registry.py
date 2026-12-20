from dataclasses import dataclass, field

from app.ai_gateway.base import AIProvider, AIProviderError, AITaskType
from app.ai_gateway.gemini import GeminiProvider
from app.ai_gateway.ollama import OllamaProvider
from app.core.config import settings


@dataclass
class ProviderStats:
    requests: int = 0
    errors: int = 0
    last_error: str | None = None
    is_active: bool = True


class AIGatewayRegistry:
    """Central registry for AI providers, task-based routing, and usage/error stats."""

    def __init__(self) -> None:
        self._providers: dict[str, AIProvider] = {
            "gemini": GeminiProvider(),
            "ollama": OllamaProvider(),
        }
        self._stats: dict[str, ProviderStats] = {
            "gemini": ProviderStats(),
            "ollama": ProviderStats(),
        }
        self._task_routes: dict[str, tuple[str, str | None]] = {
            t.value: (settings.AETHER_AI_DEFAULT_PROVIDER, None) for t in AITaskType
        }

    def register_provider(self, provider: AIProvider) -> None:
        self._providers[provider.provider_name] = provider
        self._stats.setdefault(provider.provider_name, ProviderStats())

    def get_provider(self, name: str) -> AIProvider:
        if name not in self._providers:
            raise AIProviderError(name, "UNKNOWN_PROVIDER", f"Provider '{name}' is not registered")
        if not self._stats[name].is_active:
            raise AIProviderError(name, "PROVIDER_INACTIVE", f"Provider '{name}' is deactivated")
        return self._providers[name]

    def set_provider_active(self, name: str, active: bool) -> None:
        if name not in self._stats:
            raise AIProviderError(name, "UNKNOWN_PROVIDER", f"Provider '{name}' is not registered")
        self._stats[name].is_active = active

    def set_task_route(self, task: AITaskType, provider_name: str, model: str | None = None) -> None:
        self.get_provider(provider_name)
        self._task_routes[task.value] = (provider_name, model)

    def get_task_route(self, task: AITaskType) -> tuple[str, str | None]:
        return self._task_routes.get(task.value, (settings.AETHER_AI_DEFAULT_PROVIDER, None))

    def record_success(self, provider_name: str) -> None:
        self._stats[provider_name].requests += 1

    def record_error(self, provider_name: str, error: str) -> None:
        self._stats[provider_name].requests += 1
        self._stats[provider_name].errors += 1
        self._stats[provider_name].last_error = error

    def list_status(self) -> dict[str, dict]:
        return {
            name: {
                "is_active": st.is_active,
                "requests": st.requests,
                "errors": st.errors,
                "last_error": st.last_error,
            }
            for name, st in self._stats.items()
        }


ai_registry = AIGatewayRegistry()
