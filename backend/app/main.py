from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_v1_router
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.middleware.http import RateLimitMiddleware, RequestContextMiddleware


def create_app() -> FastAPI:
    """Create and configure the AETHER FastAPI modular monolith."""
    app = FastAPI(
        title=settings.AETHER_APP_NAME,
        description="AETHER Personal Intelligence Platform API",
        version=settings.AETHER_VERSION,
        docs_url="/docs" if settings.AETHER_ENV != "production" else None,
        redoc_url="/redoc" if settings.AETHER_ENV != "production" else None,
    )

    register_exception_handlers(app)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(RateLimitMiddleware, max_per_minute=settings.AETHER_RATE_LIMIT_PER_MINUTE)
    app.add_middleware(RequestContextMiddleware)

    app.include_router(api_v1_router)
    return app


app = create_app()
