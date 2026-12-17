import logging
import time
import uuid

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1 import routes_dashboard, routes_health, routes_insights
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.storage.database import DatabaseError

settings = get_settings()
configure_logging(settings.log_level)
logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version="0.2.0",
        description=(
            "AI Engineering Insights Hub API — collects public data from GitHub, Hugging Face, "
            "and Stack Exchange, stores raw and processed layers in Supabase PostgreSQL, "
            "and enforces JWT + RBAC access controls."
        ),
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Demo-Persona"],
    )

    @app.exception_handler(DatabaseError)
    async def handle_database_error(_request: Request, exc: DatabaseError) -> JSONResponse:
        logger.error("Unhandled DatabaseError", extra={"ctx": {"error": str(exc)}})
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"detail": str(exc)},
        )

    @app.middleware("http")
    async def structured_request_logging(request: Request, call_next):
        request_id = str(uuid.uuid4())
        started = time.perf_counter()
        response = await call_next(request)
        duration_ms = round((time.perf_counter() - started) * 1000, 2)
        logger.info(
            "HTTP request completed",
            extra={
                "ctx": {
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": response.status_code,
                    "duration_ms": duration_ms,
                }
            },
        )
        response.headers["X-Request-Id"] = request_id
        return response

    app.include_router(routes_health.router)
    app.include_router(routes_dashboard.router)
    app.include_router(routes_insights.router)
    return app


app = create_app()
