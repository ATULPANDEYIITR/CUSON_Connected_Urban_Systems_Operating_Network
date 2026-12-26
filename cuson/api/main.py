"""FastAPI application for authenticated, database-backed CUSON investigations."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from .. import __version__
from .config import get_settings
from .db import SessionLocal
from .routers import audit, auth, cases, users


class RequestBodyTooLarge(Exception):
    """Raised when a streamed request exceeds the configured byte limit."""


class RequestSizeLimitMiddleware:
    """Enforce request-size limits for both Content-Length and streamed bodies."""

    def __init__(self, app, max_bytes: int):
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        content_length = headers.get(b"content-length")
        if content_length is not None:
            try:
                declared_size = int(content_length)
            except ValueError:
                response = JSONResponse(
                    status_code=400,
                    content={"detail": "Invalid Content-Length header"},
                )
                await response(scope, receive, send)
                return
            if declared_size < 0 or declared_size > self.max_bytes:
                response = JSONResponse(
                    status_code=413,
                    content={"detail": "Request body exceeds the configured size limit"},
                )
                await response(scope, receive, send)
                return

        received_bytes = 0

        async def limited_receive():
            nonlocal received_bytes
            message = await receive()
            if message.get("type") == "http.request":
                received_bytes += len(message.get("body", b""))
                if received_bytes > self.max_bytes:
                    raise RequestBodyTooLarge()
            return message

        try:
            await self.app(scope, limited_receive, send)
        except RequestBodyTooLarge:
            response = JSONResponse(
                status_code=413,
                content={"detail": "Request body exceeds the configured size limit"},
            )
            await response(scope, receive, send)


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
app.add_middleware(
    RequestSizeLimitMiddleware,
    max_bytes=get_settings().max_request_bytes,
)

app.include_router(auth.router, prefix="/api/v1")
app.include_router(users.router, prefix="/api/v1")
app.include_router(cases.router, prefix="/api/v1")
app.include_router(audit.router, prefix="/api/v1")


@app.get("/health/live", tags=["health"])
def live_health():
    return {"status": "ok", "application": "CUSON", "version": __version__}


@app.get("/health/ready", tags=["health"])
def ready_health():
    session = SessionLocal()
    try:
        session.execute(text("SELECT 1"))
        session.execute(text("SELECT version_num FROM alembic_version")).first()
        session.execute(text("SELECT 1 FROM users LIMIT 0"))
    except SQLAlchemyError:
        return JSONResponse(
            status_code=503,
            content={"status": "not_ready", "database": "unavailable_or_unmigrated"},
        )
    finally:
        session.close()
    return {"status": "ready", "database": "available", "schema": "migrated"}
