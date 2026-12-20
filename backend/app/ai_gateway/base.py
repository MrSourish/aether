from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class AITaskType(StrEnum):
    EXTRACTION = "extraction"
    CONSOLIDATION = "consolidation"
    DOCUMENT_ANALYSIS = "document_analysis"
    CLASSIFICATION = "classification"
    SUMMARISATION = "summarisation"
    REASONING = "reasoning"
    DATASET_PREPARATION = "dataset_preparation"


@dataclass(frozen=True)
class AIResponse:
    """Standardized response returned by any AI provider."""

    content: str
    provider: str
    model: str
    usage: dict[str, Any] = field(default_factory=dict)


class AIProviderError(Exception):
    """Normalized error raised by any AI provider."""

    def __init__(self, provider: str, code: str, message: str, retryable: bool = False) -> None:
        self.provider = provider
        self.code = code
        self.message = message
        self.retryable = retryable
        super().__init__(f"[{provider}:{code}] {message}")


class AIProvider(ABC):
    """Provider-independent interface for AI reasoning and embeddings."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Unique identifier for the provider (e.g., 'gemini', 'ollama')."""

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        *,
        model: str | None = None,
        system_prompt: str | None = None,
        timeout_seconds: float = 30.0,
    ) -> AIResponse:
        """Generate a text completion from the provider."""

    @abstractmethod
    async def embed(self, text: str, *, timeout_seconds: float = 15.0) -> list[float]:
        """Generate a vector embedding for semantic storage and retrieval."""

    @abstractmethod
    async def health_check(self) -> bool:
        """Verify provider connectivity and credentials."""
