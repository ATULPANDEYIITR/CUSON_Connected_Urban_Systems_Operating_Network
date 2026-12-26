"""Central permission map for the CUSON single-tenant API."""

from __future__ import annotations

from fastapi import Depends, HTTPException, status

from .schemas import UserSummary


ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    "admin": frozenset({
        "users:read", "users:create", "users:update", "users:reset_password",
        "cases:read", "cases:create", "cases:update", "cases:assign",
        "notes:create", "analyses:create", "audit:read",
    }),
    "investigator": frozenset({
        "cases:read", "cases:create", "cases:update", "cases:update_own",
        "notes:create", "analyses:create", "audit:read_own",
    }),
    "analyst": frozenset({
        "cases:read", "analyses:create",
    }),
    "viewer": frozenset({
        "cases:read",
    }),
}


def has_permission(role: str, permission: str) -> bool:
    return permission in ROLE_PERMISSIONS.get(role, frozenset())


def require_permission(permission: str):
    """Create a dependency that denies access unless the current role has a permission."""
    from .dependencies import get_current_user

    def checker(user=Depends(get_current_user)):
        if not has_permission(user.role, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient role permissions",
            )
        return user

    return checker
