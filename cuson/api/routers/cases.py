"""Investigation case CRUD, notes, analysis snapshots, assignment, and audit APIs."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from ...comparison import compare_scenarios
from ...engine import analyze_single_service_outages, plan_recovery, simulate
from ...models import Scenario, ScenarioError
from ..audit import record_audit
from ..db import get_db
from ..dependencies import get_current_user
from ..models import (
    AuditEvent,
    CaseAnalysis,
    CaseNote,
    InvestigationCase,
    User,
)
from ..permissions import require_permission
from ..schemas import (
    AuditEventList,
    AuditEventOut,
    CaseAnalysisCreate,
    CaseAnalysisOut,
    CaseAssignment,
    CaseCreate,
    CaseList,
    CaseNoteCreate,
    CaseNoteOut,
    CaseOut,
    CaseUpdate,
)


router = APIRouter(prefix="/cases", tags=["investigation cases"])

_ALLOWED_STATUS_TRANSITIONS = {
    "open": {"in_progress", "closed"},
    "in_progress": {"under_review", "closed"},
    "under_review": {"in_progress", "closed"},
    "closed": {"archived"},
    "archived": set(),
}
_MAX_SCENARIO_SNAPSHOT_BYTES = 1_048_576


def _case_query_scope(query, user: User):
    if user.role == "investigator":
        return query.where(
            or_(
                InvestigationCase.created_by_id == user.id,
                InvestigationCase.assigned_to_id == user.id,
            )
        )
    return query


def _get_case(session: Session, case_id: str, user: User) -> InvestigationCase:
    case = session.get(InvestigationCase, case_id)
    if case is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")
    if user.role == "investigator" and (
        case.created_by_id != user.id and case.assigned_to_id != user.id
    ):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")
    return case


def _get_writable_case(session: Session, case_id: str, user: User) -> InvestigationCase:
    case = _get_case(session, case_id, user)
    if user.role == "investigator" and (
        case.created_by_id != user.id and case.assigned_to_id != user.id
    ):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")
    if user.role not in {"admin", "investigator"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This role cannot modify case details",
        )
    return case


def _snapshot_size(payload: dict[str, Any], label: str) -> None:
    try:
        size = len(json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8"))
    except (TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"{label} must contain valid JSON values",
        ) from exc
    if size > _MAX_SCENARIO_SNAPSHOT_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"{label} exceeds the 1 MiB scenario limit",
        )


def _make_analysis(body: CaseAnalysisCreate) -> tuple[dict[str, Any], dict[str, Any] | None]:
    _snapshot_size(body.baseline_scenario, "baseline_scenario")
    if body.candidate_scenario is not None:
        _snapshot_size(body.candidate_scenario, "candidate_scenario")

    try:
        baseline = Scenario.from_dict(body.baseline_scenario)
        candidate = (
            Scenario.from_dict(body.candidate_scenario)
            if body.candidate_scenario is not None
            else None
        )
        if body.analysis_type == "simulation":
            if candidate is not None:
                raise ScenarioError("candidate_scenario is only valid for comparison")
            report = simulate(baseline).to_dict()
        elif body.analysis_type == "outage":
            if candidate is not None:
                raise ScenarioError("candidate_scenario is only valid for comparison")
            report = analyze_single_service_outages(baseline).to_dict()
        elif body.analysis_type == "recovery":
            if candidate is not None:
                raise ScenarioError("candidate_scenario is only valid for comparison")
            report = plan_recovery(baseline, crews=body.crews).to_dict()
        else:
            if candidate is None:
                raise ScenarioError("comparison analysis requires candidate_scenario")
            report = compare_scenarios(baseline, candidate).to_dict()
    except ScenarioError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    return report, body.candidate_scenario


@router.get("", response_model=CaseList)
def list_cases(
    session: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_permission("cases:read"))],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    q: str | None = Query(default=None, min_length=1, max_length=160),
    case_status: str | None = Query(
        default=None,
        alias="status",
        pattern="^(open|in_progress|under_review|closed|archived)$",
    ),
    priority: str | None = Query(default=None, pattern="^(low|normal|high|critical)$"),
) -> CaseList:
    query = _case_query_scope(select(InvestigationCase), user)
    count_query = _case_query_scope(
        select(func.count()).select_from(InvestigationCase), user
    )
    if q:
        criterion = or_(
            InvestigationCase.case_number.ilike(f"%{q.strip()}%"),
            InvestigationCase.title.ilike(f"%{q.strip()}%"),
            InvestigationCase.description.ilike(f"%{q.strip()}%"),
        )
        query = query.where(criterion)
        count_query = count_query.where(criterion)
    if case_status:
        query = query.where(InvestigationCase.status == case_status)
        count_query = count_query.where(InvestigationCase.status == case_status)
    if priority:
        query = query.where(InvestigationCase.priority == priority)
        count_query = count_query.where(InvestigationCase.priority == priority)
    total = session.scalar(count_query) or 0
    items = session.scalars(
        query.order_by(
            InvestigationCase.updated_at.desc(),
            InvestigationCase.id.asc(),
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return CaseList(items=items, total=total, page=page, page_size=page_size)


@router.post("", response_model=CaseOut, status_code=status.HTTP_201_CREATED)
def create_case(
    body: CaseCreate,
    session: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_permission("cases:create"))],
) -> InvestigationCase:
    case_id = str(uuid.uuid4())
    case = InvestigationCase(
        id=case_id,
        case_number=f"CUS-{datetime.now(timezone.utc).year}-{case_id[:8].upper()}",
        title=body.title,
        description=body.description,
        category=body.category,
        priority=body.priority,
        status="open",
        created_by_id=user.id,
        assigned_to_id=user.id if user.role == "investigator" else None,
        version=1,
    )
    session.add(case)
    session.flush()
    record_audit(
        session,
        action="cases.created",
        object_type="case",
        object_id=case.id,
        case_id=case.id,
        actor_user_id=user.id,
        details={"case_number": case.case_number, "priority": case.priority},
    )
    session.commit()
    session.refresh(case)
    return case


@router.get("/{case_id}", response_model=CaseOut)
def get_case(
    case_id: str,
    session: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_permission("cases:read"))],
) -> InvestigationCase:
    return _get_case(session, case_id, user)


@router.patch("/{case_id}", response_model=CaseOut)
def update_case(
    case_id: str,
    body: CaseUpdate,
    session: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_permission("cases:update"))],
) -> InvestigationCase:
    case = _get_writable_case(session, case_id, user)
    changes = body.model_dump(exclude_unset=True)
    expected_version = changes.pop("expected_version")
    changes = {key: value for key, value in changes.items() if value is not None}
    if not changes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No changes supplied",
        )
    if "status" in changes and changes["status"] != case.status:
        if changes["status"] not in _ALLOWED_STATUS_TRANSITIONS[case.status]:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Invalid case status transition: {case.status} -> {changes['status']}",
            )
    update_values = dict(changes)
    update_values["version"] = case.version + 1
    update_values["updated_at"] = func.now()
    result = session.execute(
        update(InvestigationCase)
        .where(
            InvestigationCase.id == case.id,
            InvestigationCase.version == expected_version,
        )
        .values(**update_values)
    )
    if result.rowcount != 1:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Case was modified by another request; reload it and retry",
        )
    record_audit(
        session,
        action="cases.updated",
        object_type="case",
        object_id=case.id,
        case_id=case.id,
        actor_user_id=user.id,
        details={
            "changed_fields": sorted(changes),
            "status": case.status,
            "priority": case.priority,
            "version": expected_version + 1,
        },
    )
    session.commit()
    session.refresh(case)
    return case


@router.patch("/{case_id}/assignment", response_model=CaseOut)
def assign_case(
    case_id: str,
    body: CaseAssignment,
    session: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_permission("cases:assign"))],
) -> InvestigationCase:
    case = session.get(InvestigationCase, case_id)
    if case is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")
    assignee = None
    if body.assigned_to_id is not None:
        assignee = session.get(User, body.assigned_to_id)
        if assignee is None or not assignee.is_active or assignee.role != "investigator":
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Assignee must be an active investigator",
            )
    previous_assignee = case.assigned_to_id
    new_version = body.expected_version + 1
    result = session.execute(
        update(InvestigationCase)
        .where(
            InvestigationCase.id == case.id,
            InvestigationCase.version == body.expected_version,
        )
        .values(
            assigned_to_id=body.assigned_to_id,
            version=new_version,
            updated_at=func.now(),
        )
    )
    if result.rowcount != 1:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Case was modified by another request; reload it and retry",
        )
    case.assigned_to_id = body.assigned_to_id
    case.version = new_version
    record_audit(
        session,
        action="cases.assigned",
        object_type="case",
        object_id=case.id,
        case_id=case.id,
        actor_user_id=user.id,
        details={
            "previous_assignee_id": previous_assignee,
            "assigned_to_id": case.assigned_to_id,
            "version": case.version,
        },
    )
    session.commit()
    session.refresh(case)
    return case


@router.get("/{case_id}/notes", response_model=list[CaseNoteOut])
def list_case_notes(
    case_id: str,
    session: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_permission("cases:read"))],
    limit: int = Query(default=100, ge=1, le=200),
    before_id: str | None = None,
) -> list[CaseNote]:
    _get_case(session, case_id, user)
    query = select(CaseNote).where(CaseNote.case_id == case_id)
    if before_id:
        before = session.get(CaseNote, before_id)
        if before is not None and before.case_id == case_id:
            query = query.where(CaseNote.created_at < before.created_at)
    return list(
        session.scalars(
            query.order_by(CaseNote.created_at.desc(), CaseNote.id.desc()).limit(limit)
        ).all()
    )


@router.post(
    "/{case_id}/notes",
    response_model=CaseNoteOut,
    status_code=status.HTTP_201_CREATED,
)
def add_case_note(
    case_id: str,
    body: CaseNoteCreate,
    session: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_permission("notes:create"))],
) -> CaseNote:
    _get_case(session, case_id, user)
    note = CaseNote(case_id=case_id, author_id=user.id, body=body.body)
    session.add(note)
    session.flush()
    record_audit(
        session,
        action="cases.note_added",
        object_type="case_note",
        object_id=note.id,
        case_id=case_id,
        actor_user_id=user.id,
        details={"note_id": note.id},
    )
    session.commit()
    session.refresh(note)
    return note


@router.get("/{case_id}/analyses", response_model=list[CaseAnalysisOut])
def list_case_analyses(
    case_id: str,
    session: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_permission("cases:read"))],
    limit: int = Query(default=50, ge=1, le=100),
) -> list[CaseAnalysis]:
    _get_case(session, case_id, user)
    return list(
        session.scalars(
            select(CaseAnalysis)
            .where(CaseAnalysis.case_id == case_id)
            .order_by(CaseAnalysis.created_at.desc(), CaseAnalysis.id.asc())
            .limit(limit)
        ).all()
    )


@router.post(
    "/{case_id}/analyses",
    response_model=CaseAnalysisOut,
    status_code=status.HTTP_201_CREATED,
)
def add_case_analysis(
    case_id: str,
    body: CaseAnalysisCreate,
    session: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_permission("analyses:create"))],
) -> CaseAnalysis:
    _get_case(session, case_id, user)
    report, candidate_snapshot = _make_analysis(body)
    analysis = CaseAnalysis(
        case_id=case_id,
        author_id=user.id,
        analysis_type=body.analysis_type,
        baseline_scenario=body.baseline_scenario,
        candidate_scenario=candidate_snapshot,
        report=report,
    )
    session.add(analysis)
    session.flush()
    record_audit(
        session,
        action="cases.analysis_added",
        object_type="case_analysis",
        object_id=analysis.id,
        case_id=case_id,
        actor_user_id=user.id,
        details={"analysis_type": body.analysis_type, "analysis_id": analysis.id},
    )
    session.commit()
    session.refresh(analysis)
    return analysis


@router.get("/{case_id}/audit", response_model=AuditEventList)
def list_case_audit(
    case_id: str,
    session: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
) -> AuditEventList:
    _get_case(session, case_id, user)
    if user.role not in {"admin", "investigator"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient role permissions",
        )
    query = select(AuditEvent).where(AuditEvent.case_id == case_id)
    total = session.scalar(
        select(func.count()).select_from(AuditEvent).where(AuditEvent.case_id == case_id)
    ) or 0
    events = session.scalars(
        query.order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return AuditEventList(items=events, total=total, page=page, page_size=page_size)
