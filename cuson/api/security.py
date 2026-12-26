"""Password hashing and short-lived JWT access tokens."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import secrets
from typing import Any

import jwt
from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import get_settings
from .models import User


_password_hasher = PasswordHash.recommended()
_dummy_password_hash = _password_hasher.hash(secrets.token_urlsafe(32))


def hash_password(password: str) -> str:
    return _password_hasher.hash(password)


def verify_password(password: str, encoded_hash: str) -> bool:
    try:
        return _password_hasher.verify(password, encoded_hash)
    except Exception:
        # A malformed stored hash must fail closed rather than produce a 500.
        return False


def create_access_token(user: User) -> tuple[str, int]:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    lifetime = timedelta(minutes=settings.access_token_minutes)
    payload: dict[str, Any] = {
        "sub": user.id,
        "ver": user.token_version,
        "iat": now,
        "exp": now + lifetime,
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "jti": secrets.token_urlsafe(16),
    }
    token = jwt.encode(payload, settings.jwt_secret, algorithm="HS256")
    return token, int(lifetime.total_seconds())


def decode_access_token(token: str) -> dict[str, Any]:
    settings = get_settings()
    return jwt.decode(
        token,
        settings.jwt_secret,
        algorithms=["HS256"],
        issuer=settings.jwt_issuer,
        audience=settings.jwt_audience,
        options={"require": ["sub", "ver", "iat", "exp", "iss", "aud", "jti"]},
    )


def get_user_for_token(session: Session, payload: dict[str, Any]) -> User | None:
    user_id = payload.get("sub")
    if not isinstance(user_id, str):
        return None
    user = session.scalar(select(User).where(User.id == user_id))
    if user is None or not user.is_active:
        return None
    token_version = payload.get("ver")
    if isinstance(token_version, bool) or token_version != user.token_version:
        return None
    return user


def get_dummy_password_hash() -> str:
    """Return a process-local Argon2 hash for timing-resistant unknown-user checks."""
    return _dummy_password_hash
