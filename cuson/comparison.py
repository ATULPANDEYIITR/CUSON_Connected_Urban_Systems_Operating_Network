"""Scenario-to-scenario comparison for CUSON simulation results."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .engine import simulate
from .models import Scenario


COMPARISON_METHOD = "scenario_to_scenario_weighted_coverage"
_CHANGE_EPSILON = 1e-9
_CHANGE_TYPES = (
    "improved",
    "regressed",
    "availability_changed",
    "added",
    "removed",
    "unchanged",
)


def _rounded(value: float | None, digits: int = 6) -> float | None:
    return None if value is None else round(value, digits)


@dataclass(frozen=True)
class ServiceComparison:
    """Dimensionless before/after metrics for one service ID."""

    service_id: str
    change_type: str
    baseline_name: str | None
    candidate_name: str | None
    baseline_sector: str | None
    candidate_sector: str | None
    baseline_unit: str | None
    candidate_unit: str | None
    baseline_effective_availability: float | None
    candidate_effective_availability: float | None
    effective_availability_change_percentage_points: float | None
    baseline_demand_coverage: float | None
    candidate_demand_coverage: float | None
    coverage_change_percentage_points: float | None
    baseline_status: str | None
    candidate_status: str | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "service_id": self.service_id,
            "change_type": self.change_type,
            "baseline_name": self.baseline_name,
            "candidate_name": self.candidate_name,
            "baseline_sector": self.baseline_sector,
            "candidate_sector": self.candidate_sector,
            "baseline_unit": self.baseline_unit,
            "candidate_unit": self.candidate_unit,
            "baseline_effective_availability": _rounded(self.baseline_effective_availability),
            "candidate_effective_availability": _rounded(self.candidate_effective_availability),
            "effective_availability_change_percentage_points": _rounded(
                self.effective_availability_change_percentage_points, 4
            ),
            "baseline_demand_coverage": _rounded(self.baseline_demand_coverage),
            "candidate_demand_coverage": _rounded(self.candidate_demand_coverage),
            "coverage_change_percentage_points": _rounded(
                self.coverage_change_percentage_points, 4
            ),
            "baseline_status": self.baseline_status,
            "candidate_status": self.candidate_status,
        }


@dataclass(frozen=True)
class ScenarioComparisonReport:
    """Comparison of two independently simulated scenario configurations."""

    baseline_scenario: str
    candidate_scenario: str
    baseline_service_count: int
    candidate_service_count: int
    baseline_city_coverage: float
    candidate_city_coverage: float
    city_coverage_change_percentage_points: float
    baseline_mean_availability: float
    candidate_mean_availability: float
    mean_availability_change_percentage_points: float
    baseline_status: str
    candidate_status: str
    added_service_ids: tuple[str, ...]
    removed_service_ids: tuple[str, ...]
    services: tuple[ServiceComparison, ...]

    def to_dict(self) -> dict[str, Any]:
        counts = {
            change_type: sum(item.change_type == change_type for item in self.services)
            for change_type in _CHANGE_TYPES
        }
        return {
            "comparison_method": COMPARISON_METHOD,
            "baseline_scenario": self.baseline_scenario,
            "candidate_scenario": self.candidate_scenario,
            "baseline_service_count": self.baseline_service_count,
            "candidate_service_count": self.candidate_service_count,
            "baseline_city_coverage": _rounded(self.baseline_city_coverage),
            "candidate_city_coverage": _rounded(self.candidate_city_coverage),
            "city_coverage_change_percentage_points": _rounded(
                self.city_coverage_change_percentage_points, 4
            ),
            "baseline_mean_availability": _rounded(self.baseline_mean_availability),
            "candidate_mean_availability": _rounded(self.candidate_mean_availability),
            "mean_availability_change_percentage_points": _rounded(
                self.mean_availability_change_percentage_points, 4
            ),
            "baseline_status": self.baseline_status,
            "candidate_status": self.candidate_status,
            "added_service_ids": list(self.added_service_ids),
            "removed_service_ids": list(self.removed_service_ids),
            "change_counts": counts,
            "services": [item.to_dict() for item in self.services],
            "interpretation": (
                "Positive percentage-point changes indicate improved modeled coverage "
                "or availability. Service coverage and availability are dimensionless "
                "ratios; physical units are not converted or subtracted. City-wide "
                "scores depend on each scenario's service portfolio and priority weights, "
                "so changes in service membership or weights affect comparability. "
                "This is a deterministic scenario comparison, not a forecast."
            ),
        }


def compare_scenarios(
    baseline_scenario: Scenario,
    candidate_scenario: Scenario,
) -> ScenarioComparisonReport:
    """Compare service-level and city-wide results without mixing physical units."""
    baseline_report = simulate(baseline_scenario)
    candidate_report = simulate(candidate_scenario)

    baseline_by_id = {item.service_id: item for item in baseline_report.services}
    candidate_by_id = {item.service_id: item for item in candidate_report.services}
    all_ids = sorted(set(baseline_by_id) | set(candidate_by_id))

    comparisons: list[ServiceComparison] = []
    added: list[str] = []
    removed: list[str] = []

    for service_id in all_ids:
        before = baseline_by_id.get(service_id)
        after = candidate_by_id.get(service_id)

        if before is None:
            change_type = "added"
            added.append(service_id)
            availability_delta = None
            coverage_delta = None
        elif after is None:
            change_type = "removed"
            removed.append(service_id)
            availability_delta = None
            coverage_delta = None
        else:
            availability_delta = (
                after.effective_availability - before.effective_availability
            ) * 100.0
            coverage_delta = (
                after.demand_coverage - before.demand_coverage
            ) * 100.0
            if coverage_delta > _CHANGE_EPSILON * 100.0:
                change_type = "improved"
            elif coverage_delta < -_CHANGE_EPSILON * 100.0:
                change_type = "regressed"
            elif abs(availability_delta) > _CHANGE_EPSILON * 100.0:
                change_type = "availability_changed"
            else:
                change_type = "unchanged"

        comparisons.append(ServiceComparison(
            service_id=service_id,
            change_type=change_type,
            baseline_name=None if before is None else before.name,
            candidate_name=None if after is None else after.name,
            baseline_sector=None if before is None else before.sector,
            candidate_sector=None if after is None else after.sector,
            baseline_unit=None if before is None else before.unit,
            candidate_unit=None if after is None else after.unit,
            baseline_effective_availability=(
                None if before is None else before.effective_availability
            ),
            candidate_effective_availability=(
                None if after is None else after.effective_availability
            ),
            effective_availability_change_percentage_points=availability_delta,
            baseline_demand_coverage=(
                None if before is None else before.demand_coverage
            ),
            candidate_demand_coverage=(
                None if after is None else after.demand_coverage
            ),
            coverage_change_percentage_points=coverage_delta,
            baseline_status=None if before is None else before.status,
            candidate_status=None if after is None else after.status,
        ))

    # Put the largest shared-service changes first, then portfolio additions/removals,
    # and finally unchanged services. Stable IDs make ties deterministic.
    comparisons.sort(key=lambda item: (
        item.change_type == "unchanged",
        item.change_type in {"added", "removed"},
        -max(
            abs(item.coverage_change_percentage_points or 0.0),
            abs(item.effective_availability_change_percentage_points or 0.0),
        ),
        item.service_id,
    ))

    return ScenarioComparisonReport(
        baseline_scenario=baseline_report.scenario,
        candidate_scenario=candidate_report.scenario,
        baseline_service_count=baseline_report.service_count,
        candidate_service_count=candidate_report.service_count,
        baseline_city_coverage=baseline_report.demand_coverage,
        candidate_city_coverage=candidate_report.demand_coverage,
        city_coverage_change_percentage_points=(
            candidate_report.demand_coverage - baseline_report.demand_coverage
        ) * 100.0,
        baseline_mean_availability=baseline_report.mean_availability,
        candidate_mean_availability=candidate_report.mean_availability,
        mean_availability_change_percentage_points=(
            candidate_report.mean_availability - baseline_report.mean_availability
        ) * 100.0,
        baseline_status=baseline_report.status,
        candidate_status=candidate_report.status,
        added_service_ids=tuple(added),
        removed_service_ids=tuple(removed),
        services=tuple(comparisons),
    )
