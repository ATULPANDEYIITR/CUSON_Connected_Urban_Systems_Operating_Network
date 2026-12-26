"""Scenario loading and report presentation helpers."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .comparison import ScenarioComparisonReport
from .engine import OutageAnalysisReport, RecoveryPlanReport, SimulationReport
from .models import Scenario, ScenarioError


MAX_SCENARIO_BYTES = 1_048_576


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ScenarioError(f"duplicate JSON object key: {key}")
        result[key] = value
    return result


def _reject_non_finite_constant(value: str) -> None:
    raise ScenarioError(f"non-standard JSON numeric constant is not allowed: {value}")


def load_scenario(path: str | Path) -> Scenario:
    source = Path(path)
    try:
        with source.open("rb") as handle:
            raw_bytes = handle.read(MAX_SCENARIO_BYTES + 1)
    except OSError as exc:
        raise ScenarioError(f"cannot read scenario file '{source}': {exc.strerror or exc}") from exc

    if len(raw_bytes) > MAX_SCENARIO_BYTES:
        raise ScenarioError(f"scenario file exceeds the {MAX_SCENARIO_BYTES}-byte size limit")

    try:
        raw_text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ScenarioError(f"scenario file '{source}' must use valid UTF-8 encoding") from exc

    try:
        raw: Any = json.loads(
            raw_text,
            object_pairs_hook=_unique_object,
            parse_constant=_reject_non_finite_constant,
        )
    except ScenarioError:
        raise
    except (json.JSONDecodeError, RecursionError) as exc:
        if isinstance(exc, json.JSONDecodeError):
            message = f"invalid JSON in '{source}' at line {exc.lineno}, column {exc.colno}: {exc.msg}"
        else:
            message = f"JSON nesting in '{source}' is too deep"
        raise ScenarioError(message) from exc
    return Scenario.from_dict(raw)


def render_text(report: SimulationReport) -> str:
    lines = [
        f"CUSON | {report.scenario}",
        "=" * (8 + len(report.scenario)),
        f"System status: {report.status.upper()}",
        f"Priority-weighted service coverage: {report.demand_coverage:.1%}",
        f"Mean service availability: {report.mean_availability:.1%}",
        "",
        "Service results:",
    ]
    for result in report.services:
        lines.append(
            f"- {result.name} [{result.sector}]: {result.status}; "
            f"availability {result.effective_availability:.1%}; "
            f"coverage {result.demand_coverage:.1%}; "
            f"priority weight {result.priority_weight:g}"
        )
        for impact in result.dependency_impacts:
            if impact.multiplier < 1.0:
                lines.append(
                    f"    dependency {impact.service_id}: "
                    f"{impact.upstream_availability:.1%} available "
                    f"(impact multiplier {impact.multiplier:.2f})"
                )
    return "\n".join(lines)


def render_json(
    report: SimulationReport
    | OutageAnalysisReport
    | RecoveryPlanReport
    | ScenarioComparisonReport,
) -> str:
    return json.dumps(report.to_dict(), indent=2, sort_keys=True, allow_nan=False)


def render_outage_analysis_text(report: OutageAnalysisReport) -> str:
    lines = [
        f"CUSON | Single-service outage analysis: {report.scenario}",
        f"Baseline status: {report.baseline_status.upper()}",
        f"Baseline weighted coverage: {report.baseline_city_coverage:.1%}",
        "",
        "Services ranked by city-wide coverage loss:",
    ]
    for item in report.results:
        lines.append(
            f"{item.rank}. {item.outage_service_name} [{item.outage_service_sector}]: "
            f"coverage loss {item.city_coverage_loss_percentage_points:.2f} percentage points; "
            f"{item.downstream_affected_count} downstream service(s) affected"
        )
        for affected in item.downstream_affected_services:
            lines.append(
                f"    - {affected.name}: availability loss "
                f"{affected.availability_loss_percentage_points:.2f} percentage points"
            )
    lines.extend([
        "",
        "Method: each service is set to zero availability separately.",
        "This is a deterministic what-if sensitivity analysis, not an outage probability or forecast.",
    ])
    return "\n".join(lines)


def render_recovery_plan_text(report: RecoveryPlanReport) -> str:
    lines = [
        f"CUSON | Recovery plan: {report.scenario}",
        f"Available repair crews: {report.available_crews}",
        f"Baseline weighted coverage: {report.baseline_city_coverage:.1%}",
        f"Coverage after planned repairs: {report.final_city_coverage:.1%}",
        f"Total planned recovery time: {report.total_recovery_hours:.2f} hours",
        "",
        "Repair schedule:",
    ]
    if not report.tasks:
        lines.append("- No services require restoration.")
    for task in report.tasks:
        crew_labels = ", ".join(str(item) for item in task.assigned_crews)
        lines.append(
            f"{task.rank}. {task.service_name} [{task.sector}]: "
            f"hour {task.start_hour:.2f} to {task.end_hour:.2f}; "
            f"{task.crews_required} crew(s) [{crew_labels}]; "
            f"coverage gain estimate {task.coverage_gain_percentage_points:.2f} "
            f"percentage points"
        )
        if task.prerequisite_service_ids:
            lines.append("    prerequisites: " + ", ".join(task.prerequisite_service_ids))
    lines.extend([
        "",
        "Method: deterministic greedy ranking by modeled coverage gain per crew-hour.",
        "This is a planning heuristic, not a proven optimal schedule or operational instruction.",
    ])
    return "\n".join(lines)


def render_scenario_comparison_text(report: ScenarioComparisonReport) -> str:
    lines = [
        "CUSON | Scenario comparison",
        f"Baseline: {report.baseline_scenario} ({report.baseline_service_count} services)",
        f"Candidate: {report.candidate_scenario} ({report.candidate_service_count} services)",
        (
            "Priority-weighted coverage: "
            f"{report.baseline_city_coverage:.1%} -> {report.candidate_city_coverage:.1%} "
            f"({report.city_coverage_change_percentage_points:+.2f} percentage points)"
        ),
        (
            "Mean effective availability: "
            f"{report.baseline_mean_availability:.1%} -> "
            f"{report.candidate_mean_availability:.1%} "
            f"({report.mean_availability_change_percentage_points:+.2f} percentage points)"
        ),
        f"Overall status: {report.baseline_status.upper()} -> {report.candidate_status.upper()}",
        f"Added services: {len(report.added_service_ids)}; removed services: {len(report.removed_service_ids)}",
        "",
        "Service-level comparison:",
    ]
    for item in report.services:
        name = item.candidate_name or item.baseline_name or item.service_id
        if item.change_type == "added":
            lines.append(f"- {name} [{item.service_id}]: added to candidate scenario")
        elif item.change_type == "removed":
            lines.append(f"- {name} [{item.service_id}]: removed from candidate scenario")
        else:
            coverage_change = item.coverage_change_percentage_points or 0.0
            availability_change = (
                item.effective_availability_change_percentage_points or 0.0
            )
            lines.append(
                f"- {name} [{item.service_id}]: {item.change_type}; "
                f"coverage {coverage_change:+.2f} pp; "
                f"effective availability {availability_change:+.2f} pp"
            )
    lines.extend([
        "",
        "Positive percentage-point changes indicate improvement.",
        "This is a deterministic scenario comparison, not a forecast.",
        "City-wide score changes also reflect scenario service membership and priority weights.",
    ])
    return "\n".join(lines)
