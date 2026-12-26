"""Administrator view of application-wide audit events."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import AuditEvent, User
from ..permissions import require_permission
from ..schemas import AuditEventList


router = APIRouter(prefix="/audit", tags=["audit history"])


@router.get("", response_model=AuditEventList)
def list_audit_events(
    session: Annotated[Session, Depends(get_db)],
    _: Annotated[User, Depends(require_permission("audit:read"))],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    action: str | None = Query(default=None, min_length=3, max_length=64),
    object_type: str | None = Query(default=None, min_length=3, max_length=32),
) -> AuditEventList:
    query = select(AuditEvent)
    count_query = select(func.count()).select_from(AuditEvent)
    if action:
        query = query.where(AuditEvent.action == action)
        count_query = count_query.where(AuditEvent.action == action)
    if object_type:
        query = query.where(AuditEvent.object_type == object_type)
        count_query = count_query.where(AuditEvent.object_type == object_type)
    total = session.scalar(count_query) or 0
    events = session.scalars(
        query.order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return AuditEventList(items=events, total=total, page=page, page_size=page_size)
