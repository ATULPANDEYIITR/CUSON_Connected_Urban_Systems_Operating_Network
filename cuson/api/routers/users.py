"""Administrator-only named-user and role management endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..audit import record_audit
from ..db import get_db
from ..dependencies import get_current_user
from ..models import User
from ..permissions import require_permission
from ..schemas import (
    UserCreate,
    UserList,
    UserOut,
    UserPasswordReset,
    UserUpdate,
)
from ..security import hash_password


router = APIRouter(prefix="/users", tags=["named users"])


def _protect_last_administrator(
    session: Session,
    target: User,
    *,
    next_role: str | None,
    next_active: bool | None,
) -> None:
    remains_admin = (next_role is None or next_role == "admin") and (
        next_active is None or next_active is True
    )
    if target.role != "admin" or not target.is_active or remains_admin:
        return
    # Serialize last-admin transitions across workers and API replicas.
    session.execute(text("SELECT pg_advisory_xact_lock(1129663822)"))
    active_admins = session.scalar(
        select(func.count()).select_from(User).where(
            User.role == "admin",
            User.is_active.is_(True),
        )
    ) or 0
    if active_admins <= 1:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The last active administrator cannot be disabled or demoted",
        )


@router.get("", response_model=UserList)
def list_users(
    session: Annotated[Session, Depends(get_db)],
    _: Annotated[User, Depends(require_permission("users:read"))],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    q: str | None = Query(default=None, min_length=1, max_length=64),
    role: str | None = Query(default=None, pattern="^(admin|investigator|analyst|viewer)$"),
    is_active: bool | None = None,
) -> UserList:
    query = select(User)
    count_query = select(func.count()).select_from(User)
    if q:
        criterion = User.username.ilike(f"%{q.strip()}%") | User.display_name.ilike(f"%{q.strip()}%")
        query = query.where(criterion)
        count_query = count_query.where(criterion)
    if role:
        query = query.where(User.role == role)
        count_query = count_query.where(User.role == role)
    if is_active is not None:
        query = query.where(User.is_active.is_(is_active))
        count_query = count_query.where(User.is_active.is_(is_active))
    total = session.scalar(count_query) or 0
    items = session.scalars(
        query.order_by(User.username.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return UserList(items=items, total=total, page=page, page_size=page_size)


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    body: UserCreate,
    session: Annotated[Session, Depends(get_db)],
    actor: Annotated[User, Depends(require_permission("users:create"))],
) -> User:
    user = User(
        username=body.username,
        display_name=body.display_name,
        password_hash=hash_password(body.password),
        role=body.role,
        is_active=True,
    )
    session.add(user)
    try:
        session.flush()
        record_audit(
            session,
            action="users.created",
            object_type="user",
            object_id=user.id,
            actor_user_id=actor.id,
            details={"username": user.username, "role": user.role},
        )
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with that username already exists",
        ) from exc
    session.refresh(user)
    return user


@router.patch("/{user_id}", response_model=UserOut)
def update_user(
    user_id: str,
    body: UserUpdate,
    session: Annotated[Session, Depends(get_db)],
    actor: Annotated[User, Depends(require_permission("users:update"))],
) -> User:
    target = session.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    changes = body.model_dump(exclude_unset=True)
    changes = {field: value for field, value in changes.items() if value is not None}
    if not changes:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="No changes supplied")
    next_role = changes.get("role")
    next_active = changes.get("is_active")
    old_role = target.role
    old_active = target.is_active
    _protect_last_administrator(
        session, target, next_role=next_role, next_active=next_active
    )
    if target.id == actor.id and next_active is False:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An administrator cannot deactivate their own account",
        )
    for field, value in changes.items():
        if value is None:
            continue
        setattr(target, field, value)
    if "role" in changes or changes.get("is_active") is False:
        target.token_version += 1
    record_audit(
        session,
        action="users.updated",
        object_type="user",
        object_id=target.id,
        actor_user_id=actor.id,
        details={
            "changed_fields": sorted(changes),
            "old_role": old_role,
            "new_role": target.role,
            "old_is_active": old_active,
            "new_is_active": target.is_active,
        },
    )
    session.commit()
    session.refresh(target)
    return target


@router.post("/{user_id}/reset-password", status_code=status.HTTP_204_NO_CONTENT)
def reset_user_password(
    user_id: str,
    body: UserPasswordReset,
    session: Annotated[Session, Depends(get_db)],
    actor: Annotated[User, Depends(require_permission("users:reset_password"))],
):
    target = session.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    target.password_hash = hash_password(body.new_password)
    target.token_version += 1
    record_audit(
        session,
        action="users.password_reset",
        object_type="user",
        object_id=target.id,
        actor_user_id=actor.id,
        details={"tokens_revoked": True},
    )
    session.commit()
    return None
