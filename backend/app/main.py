from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_v1_router
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.database.session import AsyncSessionLocal
from app.middleware.http import RateLimitMiddleware, RequestContextMiddleware
from app.services.admin_bootstrap import bootstrap_admin


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.AETHER_ADMIN_USERNAME or settings.AETHER_ENV.strip().lower() == "production":
        async with AsyncSessionLocal.begin() as session:
            await bootstrap_admin(session, settings)
    yield


def create_app() -> FastAPI:
    """Create and configure the AETHER FastAPI modular monolith."""
    production = settings.AETHER_ENV.strip().lower() == "production"
    app = FastAPI(
        title=settings.AETHER_APP_NAME,
        description="AETHER Personal Intelligence Platform API",
        version=settings.AETHER_VERSION,
        lifespan=lifespan,
        docs_url=None if production else "/docs",
        redoc_url=None if production else "/redoc",
        openapi_url=None if production else "/openapi.json",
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
