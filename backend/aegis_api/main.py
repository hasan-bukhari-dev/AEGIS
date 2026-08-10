from __future__ import annotations

import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from aegis_api.api.router import api_router
from aegis_api.core.config import APP_NAME, APP_VERSION, get_settings
from aegis_api.core.errors import AegisError
from aegis_api.core.logging import configure_logging
from aegis_api.services.watch_runtime import watch_coordinator

configure_logging()
logger = logging.getLogger("aegis.api")


@asynccontextmanager
async def lifespan(app: FastAPI):  # noqa: ARG001
    settings = get_settings()
    logger.info("AEGIS backend starting on %s:%s", settings.host, settings.port)
    watch_coordinator.start()
    yield
    watch_coordinator.stop()
    logger.info("AEGIS backend stopped")


app = FastAPI(
    title=f"{APP_NAME} API",
    version=APP_VERSION,
    description="Local API for AEGIS Controlled Document Intelligence & Governance.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:1420", "http://127.0.0.1:1420", "tauri://localhost", "http://tauri.localhost", "https://tauri.localhost"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


@app.middleware("http")
async def correlation_middleware(request: Request, call_next):
    correlation_id = request.headers.get("X-Correlation-ID") or str(uuid.uuid4())
    request.state.correlation_id = correlation_id
    response = await call_next(request)
    response.headers["X-Correlation-ID"] = correlation_id
    return response


@app.exception_handler(AegisError)
async def aegis_error_handler(request: Request, exc: AegisError):  # noqa: ARG001
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": exc.code, "message": exc.message, "details": exc.details}},
    )


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception):
    correlation_id = getattr(request.state, "correlation_id", "unknown")
    logger.exception("Unhandled request failure", extra={"correlation_id": correlation_id})
    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": "INTERNAL_ERROR",
                "message": "AEGIS encountered an unexpected error.",
                "correlation_id": correlation_id,
            }
        },
    )

app.include_router(api_router)
