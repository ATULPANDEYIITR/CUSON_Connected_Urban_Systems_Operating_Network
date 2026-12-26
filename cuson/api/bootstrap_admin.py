"""Create the first administrator from explicit environment configuration."""

from __future__ import annotations

import os
import sys

from sqlalchemy import func, select, text

from .audit import record_audit
from .db import SessionLocal
from .models import User
from .schemas import UserCreate
from .security import hash_password


def main() -> int:
    username = os.getenv("CUSON_BOOTSTRAP_ADMIN_USERNAME", "")
    display_name = os.getenv("CUSON_BOOTSTRAP_ADMIN_DISPLAY_NAME", "")
    password = os.getenv("CUSON_BOOTSTRAP_ADMIN_PASSWORD", "")
    if not username or not display_name or not password:
        print(
            "Set CUSON_BOOTSTRAP_ADMIN_USERNAME, "
            "CUSON_BOOTSTRAP_ADMIN_DISPLAY_NAME and CUSON_BOOTSTRAP_ADMIN_PASSWORD.",
            file=sys.stderr,
        )
        return 2

    try:
        bootstrap = UserCreate(
            username=username,
            display_name=display_name,
            password=password,
            role="admin",
        )
    except Exception:
        print(
            "Invalid bootstrap administrator settings. Check username, display name, "
            "and password policy; submitted values are not logged.",
            file=sys.stderr,
        )
        return 2

    session = SessionLocal()
    try:
        session.execute(text("SELECT pg_advisory_xact_lock(1129663822)"))
        existing_users = session.scalar(select(func.count()).select_from(User)) or 0
        if existing_users:
            print(
                "Administrator bootstrap refused: the database already contains users.",
                file=sys.stderr,
            )
            return 3
        user = User(
            username=bootstrap.username,
            display_name=bootstrap.display_name,
            password_hash=hash_password(bootstrap.password),
            role="admin",
            is_active=True,
        )
        session.add(user)
        session.flush()
        record_audit(
            session,
            action="users.bootstrap_admin_created",
            object_type="user",
            object_id=user.id,
            actor_user_id=user.id,
            details={"username": user.username, "role": "admin"},
        )
        session.commit()
        print(f"Created initial administrator account '{user.username}'.")
        return 0
    except Exception as exc:
        session.rollback()
        print(
            f"Administrator bootstrap failed ({type(exc).__name__}); details are withheld.",
            file=sys.stderr,
        )
        return 1
    finally:
        session.close()


if __name__ == "__main__":
    raise SystemExit(main())
