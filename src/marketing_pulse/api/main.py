"""FastAPI application entrypoint with CORS and safe exception handling."""

import os
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from marketing_pulse import __version__
from marketing_pulse.api.auth_routes import auth_router
from marketing_pulse.api.routes import public_router, router as analytics_router


def _get_allowed_origins() -> list[str]:
    raw = os.getenv("CORS_ORIGINS", "http://127.0.0.1:5173,http://localhost:5173")
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


def create_app() -> FastAPI:
    """Create and configure the read-only Marketing Pulse FastAPI application."""
    app = FastAPI(
        title="Marketing Pulse API",
        description=(
            "Read-only B2B Marketing Data Engineering & Analytics REST API backed "
            "by MySQL 8.0 analytical views."
        ),
        version=__version__,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=_get_allowed_origins(),
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.exception_handler(Exception)
    async def safe_unhandled_exception_handler(_: Request, __: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error."},
        )

    app.include_router(public_router)
    app.include_router(auth_router)
    app.include_router(analytics_router)
    return app


app = create_app()
