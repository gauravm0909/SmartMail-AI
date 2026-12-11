"""FastAPI application entrypoint, middleware, lifecycle seeding, and exception handling."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import ai as ai_routes
from app.api.routes import analytics as analytics_routes
from app.api.routes import auth as auth_routes
from app.api.routes import gmail as gmail_routes
from app.api.routes import rules as rules_routes
from app.api.routes import settings as settings_routes
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.core.seed import seed_default_categories
import app.models  # noqa: F401 - register ORM models


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialize schema in local dev and ensure default email categories exist."""
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_default_categories(db)
    finally:
        db.close()
    yield


def create_app() -> FastAPI:
    """Build and configure the FastAPI application instance."""
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        version="1.0.0",
        description="AI-Powered Smart Email Automation System with Gmail API, Gemini & Claude.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(_: Request, exc: RequestValidationError):
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "detail": "Validation error",
                "errors": exc.errors(),
            },
        )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(_: Request, exc: HTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail},
            headers=exc.headers,
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_: Request, exc: Exception):
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "detail": "An unexpected server error occurred.",
                "error": str(exc) if settings.DEBUG else None,
            },
        )

    @app.get("/health", tags=["Health"])
    def health_check() -> dict:
        return {
            "status": "ok",
            "app": settings.APP_NAME,
            "environment": settings.APP_ENV,
            "demo_mode": settings.ENABLE_DEMO_MODE,
        }

    app.include_router(auth_routes.router, prefix=settings.API_V1_PREFIX)
    app.include_router(gmail_routes.router, prefix=settings.API_V1_PREFIX)
    app.include_router(ai_routes.router, prefix=settings.API_V1_PREFIX)
    app.include_router(rules_routes.router, prefix=settings.API_V1_PREFIX)
    app.include_router(analytics_routes.router, prefix=settings.API_V1_PREFIX)
    app.include_router(settings_routes.router, prefix=settings.API_V1_PREFIX)
    return app


app = create_app()
