from fastapi import APIRouter

from app.core.config import settings

router = APIRouter(prefix="/health", tags=["health"])


@router.get("")
async def health_check() -> dict:
    """Service healthcheck endpoint."""
    return {
        "status": "ok",
        "data": {
            "service": settings.AETHER_APP_NAME,
            "environment": settings.AETHER_ENV,
            "ai_provider": settings.AETHER_AI_DEFAULT_PROVIDER,
        },
    }
