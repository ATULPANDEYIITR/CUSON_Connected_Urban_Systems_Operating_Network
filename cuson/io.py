"""Scenario loading and report presentation helpers."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .engine import SimulationReport
from .models import Scenario, ScenarioError


def load_scenario(path: str | Path) -> Scenario:
    source = Path(path)
    try:
        raw_text = source.read_text(encoding="utf-8")
    except OSError as exc:
        raise ScenarioError(f"cannot read scenario file '{source}': {exc.strerror or exc}") from exc
    try:
        raw: Any = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise ScenarioError(f"invalid JSON in '{source}' at line {exc.lineno}, column {exc.colno}: {exc.msg}") from exc
    return Scenario.from_dict(raw)


def render_text(report: SimulationReport) -> str:
    lines = [
        f"CUSON | {report.scenario}",
        "=" * (8 + len(report.scenario)),
        f"System status: {report.status.upper()}",
        f"Demand coverage: {report.demand_coverage:.1%}",
        f"Mean service availability: {report.mean_availability:.1%}",
        "",
        "Service results:",
    ]
    for result in report.services:
        lines.append(
            f"- {result.name} [{result.sector}]: {result.status}; "
            f"availability {result.effective_availability:.1%}; "
            f"delivered {result.delivered:.1f}/{result.demand:.1f}"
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
