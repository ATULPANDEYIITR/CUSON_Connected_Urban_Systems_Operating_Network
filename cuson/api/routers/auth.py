"""Authentication endpoints using Argon2 passwords and short-lived JWTs."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import case, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from ..audit import record_audit
from ..config import get_settings
from ..db import get_db
from ..dependencies import get_current_user
from ..models import LoginThrottle, User
from ..schemas import PasswordChange, TokenResponse, UserSummary
from ..security import (
    create_access_token,
    get_dummy_password_hash,
    hash_password,
    verify_password,
)


logger = logging.getLogger("cuson.auth")
router = APIRouter(prefix="/auth", tags=["authentication"])


def _throttle_key(username: str, client_host: str) -> str:
    settings = get_settings()
    message = f"{username.strip().lower()}\0{client_host}".encode("utf-8")
    return hmac.new(settings.jwt_secret.encode("utf-8"), message, hashlib.sha256).hexdigest()


def _enforce_login_window(session: Session, key: str) -> None:
    settings = get_settings()
    record = session.get(LoginThrottle, key)
    now = datetime.now(timezone.utc)
    if record is None:
        return
    if now - record.window_started_at >= timedelta(seconds=settings.login_window_seconds):
        return
    if record.attempts >= settings.login_max_attempts:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed sign-in attempts. Try again later.",
            headers={"Retry-After": str(settings.login_window_seconds)},
        )


def _record_failed_login(session: Session, key: str) -> None:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(seconds=settings.login_window_seconds)
    statement = pg_insert(LoginThrottle).values(
        key_hash=key,
        window_started_at=now,
        attempts=1,
    )
    statement = statement.on_conflict_do_update(
        index_elements=[LoginThrottle.key_hash],
        set_={
            "attempts": case(
                (LoginThrottle.window_started_at < cutoff, 1),
                else_=LoginThrottle.attempts + 1,
            ),
            "window_started_at": case(
                (LoginThrottle.window_started_at < cutoff, now),
                else_=LoginThrottle.window_started_at,
            ),
        },
    )
    session.execute(statement)
    session.commit()


@router.post("/token", response_model=TokenResponse)
def issue_token(
    request: Request,
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    session: Annotated[Session, Depends(get_db)],
) -> TokenResponse:
    if (
        not form.username
        or len(form.username) > 64
        or not form.password
        or len(form.password) > 128
        or any(ord(character) < 32 or ord(character) == 127 for character in form.username)
        or any(ord(character) < 32 or ord(character) == 127 for character in form.password)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    client_host = request.client.host if request.client else "unknown"
    key = _throttle_key(form.username, client_host)
    _enforce_login_window(session, key)

    normalized_username = form.username.strip().lower()
    user = session.scalar(select(User).where(User.username == normalized_username))
    encoded_hash = user.password_hash if user is not None else get_dummy_password_hash()
    password_matches = verify_password(form.password, encoded_hash)

    if user is None or not user.is_active or not password_matches:
        _record_failed_login(session, key)
        logger.warning("Authentication failed for a named-user sign-in")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    throttle_record = session.get(LoginThrottle, key)
    if throttle_record is not None:
        session.delete(throttle_record)
    user.last_login_at = datetime.now(timezone.utc)
    record_audit(
        session,
        action="auth.login",
        object_type="user",
        object_id=user.id,
        actor_user_id=user.id,
        details={"login": "success"},
    )
    session.commit()
    session.refresh(user)

    token, expires_in = create_access_token(user)
    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        user=UserSummary(
            id=user.id,
            username=user.username,
            display_name=user.display_name,
            role=user.role,
        ),
    )


@router.get("/me", response_model=UserSummary)
def current_identity(
    user: Annotated[User, Depends(get_current_user)],
) -> UserSummary:
    return UserSummary(
        id=user.id,
        username=user.username,
        display_name=user.display_name,
        role=user.role,
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_db)],
) -> Response:
    user.token_version += 1
    record_audit(
        session,
        action="auth.logout",
        object_type="user",
        object_id=user.id,
        actor_user_id=user.id,
        details={"tokens_revoked": True},
    )
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    body: PasswordChange,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[Session, Depends(get_db)],
) -> Response:
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect",
        )
    if body.current_password == body.new_password:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="New password must differ from the current password",
        )
    user.password_hash = hash_password(body.new_password)
    user.token_version += 1
    record_audit(
        session,
        action="auth.password_changed",
        object_type="user",
        object_id=user.id,
        actor_user_id=user.id,
        details={"tokens_revoked": True},
    )
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
