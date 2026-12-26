"""Append-only audit event creation helper."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from .models import AuditEvent


def record_audit(
    session: Session,
    *,
    action: str,
    object_type: str,
    actor_user_id: str | None,
    object_id: str | None = None,
    case_id: str | None = None,
    details: dict[str, Any] | None = None,
) -> AuditEvent:
    event = AuditEvent(
        actor_user_id=actor_user_id,
        case_id=case_id,
        action=action,
        object_type=object_type,
        object_id=object_id,
        details=details or {},
    )
    session.add(event)
    return event
