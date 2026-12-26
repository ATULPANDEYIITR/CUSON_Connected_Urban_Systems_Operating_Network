"""FastAPI application for authenticated, database-backed CUSON investigations."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from .. import __version__
from .db import SessionLocal
from .routers import audit, auth, cases, users


app = FastAPI(
    title="CUSON Investigation API",
    description=(
        "Named-user authentication, role-based investigation case management, "
        "scenario analysis storage, and audit history."
    ),
    version=__version__,
    openapi_url="/api/openapi.json",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
)

app.include_router(auth.router, prefix="/api/v1")
app.include_router(users.router, prefix="/api/v1")
app.include_router(cases.router, prefix="/api/v1")
app.include_router(audit.router, prefix="/api/v1")


@app.middleware("http")
async def request_size_limit(request: Request, call_next):
    content_length = request.headers.get("content-length")
    if content_length is not None:
        try:
            request_bytes = int(content_length)
        except ValueError:
            return JSONResponse(
                status_code=400,
                content={"detail": "Invalid Content-Length header"},
            )
        from .config import get_settings

        if request_bytes < 0 or request_bytes > get_settings().max_request_bytes:
            return JSONResponse(
                status_code=413,
                content={"detail": "Request body exceeds the configured size limit"},
            )
    return await call_next(request)


@app.get("/health/live", tags=["health"])
def live_health():
    return {"status": "ok", "application": "CUSON", "version": __version__}


@app.get("/health/ready", tags=["health"])
def ready_health():
    session = SessionLocal()
    try:
        session.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return JSONResponse(
            status_code=503,
            content={"status": "not_ready", "database": "unavailable"},
        )
    finally:
        session.close()
    return {"status": "ready", "database": "available"}
