from functools import lru_cache
from uuid import UUID

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.schemas.auth import Username


class Settings(BaseSettings):
    """Central configuration for AETHER backend loaded from environment."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    # Application
    AETHER_ENV: str = "development"
    AETHER_APP_NAME: str = "AETHER"
    AETHER_VERSION: str = "0.1.0"
    AETHER_DEBUG: bool = False
    AETHER_LOG_LEVEL: str = "INFO"

    # Security & Encryption
    AETHER_SECRET_KEY: str = Field(default="dev-secret-key-change-in-production-32chars", min_length=16)
    AETHER_ENCRYPTION_KEY: str = ""
    AETHER_ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    AETHER_ALLOWED_ORIGINS: str = "http://localhost:5173,http://localhost:3000"
    AETHER_PASSKEY_ORIGIN: str = "http://localhost:5173"
    AETHER_RATE_LIMIT_PER_MINUTE: int = 60
    AETHER_ADMIN_USERNAME: Username | None = None
    AETHER_ADMIN_PASSWORD: SecretStr | None = None

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://aether:aether@localhost:5432/aether"
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20

    # Storage
    AETHER_STORAGE_PATH: str = "./storage/uploads"
    AETHER_VOICE_MODEL_PATH: str = "./storage/voice-models"
    AETHER_SPEAKER_THRESHOLD: float = Field(default=0.62, ge=0.5, le=0.95)

    # AI Providers
    AETHER_AI_DEFAULT_PROVIDER: str = "gemini"
    GEMINI_API_KEY: str = ""
    GEMINI_DEFAULT_MODEL: str = "gemini-2.5-flash"
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_DEFAULT_MODEL: str = "llama3.1"

    # GitHub
    GITHUB_TOKEN: str = ""
    GITHUB_DEFAULT_ORG: str = ""
    AETHER_GITHUB_REPOSITORY: str = ""
    AETHER_GITHUB_PUBLISHER_ID: UUID | None = None

    # Optional integrations
    ALPHA_VANTAGE_API_KEY: str = ""
    AETHER_HOME_URL: str = ""
    AETHER_HOME_TOKEN: str = ""
    AETHER_HOME_OPERATOR_ID: UUID | None = None
    AETHER_HOME_LIGHTS: str = ""

    @model_validator(mode="after")
    def validate_security_settings(self) -> "Settings":
        if bool(self.AETHER_ADMIN_USERNAME) != bool(self.AETHER_ADMIN_PASSWORD):
            raise ValueError("Set both AETHER_ADMIN_USERNAME and AETHER_ADMIN_PASSWORD together.")
        if self.AETHER_ADMIN_PASSWORD:
            password = self.AETHER_ADMIN_PASSWORD.get_secret_value()
            if len(password) < 15 or len(password.encode("utf-8")) > 72:
                raise ValueError("AETHER_ADMIN_PASSWORD needs at least 15 characters and at most 72 UTF-8 bytes.")
        if self.AETHER_ENV.strip().lower() == "production":
            key = self.AETHER_SECRET_KEY.strip()
            if len(key.encode("utf-8")) < 32 or key.startswith(("dev-secret-", "change-me-", "replace-with-")):
                raise ValueError("Set a unique random AETHER_SECRET_KEY of at least 32 bytes for production.")
            if self.AETHER_DEBUG:
                raise ValueError("Disable AETHER_DEBUG in production.")
        return self

    @property
    def allowed_origins_list(self) -> list[str]:
        return [o.strip() for o in self.AETHER_ALLOWED_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
