"""Scenario loading and report presentation helpers."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .engine import SimulationReport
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


def render_json(report: SimulationReport) -> str:
    return json.dumps(report.to_dict(), indent=2, sort_keys=True, allow_nan=False)
