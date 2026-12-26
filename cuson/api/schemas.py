"""Validated request and response contracts for the CUSON API."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
import re

from pydantic import BaseModel, ConfigDict, Field, field_validator


Role = Literal["admin", "investigator", "analyst", "viewer"]
CaseStatus = Literal["open", "in_progress", "under_review", "closed", "archived"]
CasePriority = Literal["low", "normal", "high", "critical"]
CaseCategory = Literal[
    "infrastructure",
    "service_disruption",
    "dependency_failure",
    "planning_review",
    "other",
]
AnalysisType = Literal["simulation", "outage", "recovery", "comparison"]


class APIModel(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)


class UserSummary(APIModel):
    id: str
    username: str
    display_name: str
    role: Role


class TokenResponse(APIModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    user: UserSummary


class PasswordChange(APIModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=12, max_length=128)

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, value: str) -> str:
        if any(ord(character) < 32 or ord(character) == 127 for character in value):
            raise ValueError("password cannot contain control characters")
        if value.strip() != value:
            raise ValueError("password cannot begin or end with whitespace")
        return value


class UserCreate(APIModel):
    username: str = Field(min_length=3, max_length=64)
    display_name: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=12, max_length=128)
    role: Role = "viewer"

    @field_validator("username")
    @classmethod
    def validate_username(cls, value: str) -> str:
        normalized = value.strip().lower()
        if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{2,63}", normalized):
            raise ValueError(
                "username must be 3-64 lowercase letters, digits, dots, underscores or hyphens"
            )
        return normalized

    @field_validator("display_name")
    @classmethod
    def validate_display_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned or any(ord(character) < 32 or ord(character) == 127 for character in cleaned):
            raise ValueError("display_name must be non-empty and contain no control characters")
        return cleaned

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        if any(ord(character) < 32 or ord(character) == 127 for character in value):
            raise ValueError("password cannot contain control characters")
        if value.strip() != value:
            raise ValueError("password cannot begin or end with whitespace")
        return value


class UserUpdate(APIModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=100)
    role: Role | None = None
    is_active: bool | None = None

    @field_validator("display_name")
    @classmethod
    def validate_updated_display_name(cls, value: str | None) -> str | None:
        if value is not None and any(
            ord(character) < 32 or ord(character) == 127 for character in value
        ):
            raise ValueError("display_name cannot contain control characters")
        return value


class UserPasswordReset(APIModel):
    new_password: str = Field(min_length=12, max_length=128)

    @field_validator("new_password")
    @classmethod
    def validate_reset_password(cls, value: str) -> str:
        if any(ord(character) < 32 or ord(character) == 127 for character in value):
            raise ValueError("password cannot contain control characters")
        if value.strip() != value:
            raise ValueError("password cannot begin or end with whitespace")
        return value


class UserOut(APIModel):
    id: str
    username: str
    display_name: str
    role: Role
    is_active: bool
    created_at: datetime
    updated_at: datetime
    last_login_at: datetime | None


class UserList(APIModel):
    items: list[UserOut]
    total: int
    page: int
    page_size: int


class CaseCreate(APIModel):
    title: str = Field(min_length=3, max_length=160)
    description: str = Field(default="", max_length=8000)
    category: CaseCategory = "other"
    priority: CasePriority = "normal"

    @field_validator("title")
    @classmethod
    def validate_case_title(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 3 or any(ord(character) < 32 or ord(character) == 127 for character in cleaned):
            raise ValueError("title must contain at least 3 printable characters")
        return cleaned


class CaseUpdate(APIModel):
    expected_version: int = Field(ge=1)
    title: str | None = Field(default=None, min_length=3, max_length=160)
    description: str | None = Field(default=None, max_length=8000)
    category: CaseCategory | None = None
    priority: CasePriority | None = None
    status: CaseStatus | None = None

    @field_validator("title")
    @classmethod
    def validate_updated_case_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if len(cleaned) < 3 or any(ord(character) < 32 or ord(character) == 127 for character in cleaned):
            raise ValueError("title must contain at least 3 printable characters")
        return cleaned


class CaseAssignment(APIModel):
    expected_version: int = Field(ge=1)
    assigned_to_id: str | None = None


class CaseOut(APIModel):
    id: str
    case_number: str
    title: str
    description: str
    category: str
    priority: str
    status: str
    created_by_id: str
    assigned_to_id: str | None
    version: int
    created_at: datetime
    updated_at: datetime


class CaseList(APIModel):
    items: list[CaseOut]
    total: int
    page: int
    page_size: int


class CaseNoteCreate(APIModel):
    body: str = Field(min_length=1, max_length=8000)

    @field_validator("body")
    @classmethod
    def validate_note_body(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("note body cannot be blank")
        if any(ord(character) < 32 and character not in "\n\t\r" for character in value):
            raise ValueError("note body contains unsupported control characters")
        return value


class CaseNoteOut(APIModel):
    id: str
    case_id: str
    author_id: str
    body: str
    created_at: datetime


class CaseAnalysisCreate(APIModel):
    analysis_type: AnalysisType
    baseline_scenario: dict[str, Any]
    candidate_scenario: dict[str, Any] | None = None
    crews: int = Field(default=2, ge=1, le=20)


class CaseAnalysisOut(APIModel):
    id: str
    case_id: str
    author_id: str
    analysis_type: str
    baseline_scenario: dict[str, Any]
    candidate_scenario: dict[str, Any] | None
    report: dict[str, Any]
    created_at: datetime


class AuditEventOut(APIModel):
    id: str
    actor_user_id: str | None
    case_id: str | None
    action: str
    object_type: str
    object_id: str | None
    details: dict[str, Any]
    created_at: datetime


class AuditEventList(APIModel):
    items: list[AuditEventOut]
    total: int
    page: int
    page_size: int
