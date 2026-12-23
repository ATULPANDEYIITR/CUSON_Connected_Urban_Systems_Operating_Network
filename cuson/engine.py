"""Deterministic dependency-aware urban service simulation."""

from __future__ import annotations

from collections import deque
from dataclasses import asdict, dataclass, replace
import math
from typing import Any

from .models import Scenario, ScenarioError


COVERAGE_METHOD = "priority_weighted_service_average"
OUTAGE_ANALYSIS_METHOD = "single_service_complete_outage"
_IMPACT_EPSILON = 1e-9


@dataclass(frozen=True)
class DependencyImpact:
    service_id: str
    upstream_availability: float
    minimum_availability: float
    multiplier: float


@dataclass(frozen=True)
class ServiceResult:
    service_id: str
    name: str
    sector: str
    unit: str
    base_availability: float
    effective_availability: float
    available_capacity: float
    demand: float
    delivered: float
    demand_coverage: float
    priority_weight: float
    status: str
    dependency_impacts: tuple[DependencyImpact, ...]

    def to_dict(self) -> dict[str, Any]:
        result = asdict(self)
        result["dependency_impacts"] = [asdict(item) for item in self.dependency_impacts]
        return result


@dataclass(frozen=True)
class SimulationReport:
    scenario: str
    services: tuple[ServiceResult, ...]
    service_count: int
    mean_availability: float
    demand_coverage: float
    status: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "scenario": self.scenario,
            "service_count": self.service_count,
            "mean_availability": round(self.mean_availability, 6),
            "demand_coverage": round(self.demand_coverage, 6),
            "coverage_method": COVERAGE_METHOD,
            "status": self.status,
            "services": [service.to_dict() for service in self.services],
        }


@dataclass(frozen=True)
class DownstreamServiceImpact:
    service_id: str
    name: str
    sector: str
    unit: str
    baseline_availability: float
    outage_availability: float
    baseline_coverage: float
    outage_coverage: float
    availability_loss_percentage_points: float
    coverage_loss_percentage_points: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "service_id": self.service_id,
            "name": self.name,
            "sector": self.sector,
            "unit": self.unit,
            "baseline_availability": round(self.baseline_availability, 6),
            "outage_availability": round(self.outage_availability, 6),
            "baseline_coverage": round(self.baseline_coverage, 6),
            "outage_coverage": round(self.outage_coverage, 6),
            "availability_loss_percentage_points": round(self.availability_loss_percentage_points, 4),
            "coverage_loss_percentage_points": round(self.coverage_loss_percentage_points, 4),
        }


@dataclass(frozen=True)
class SingleServiceOutageResult:
    rank: int
    outage_service_id: str
    outage_service_name: str
    outage_service_sector: str
    baseline_availability: float
    city_coverage_after_outage: float
    city_coverage_loss_percentage_points: float
    downstream_affected_count: int
    downstream_affected_services: tuple[DownstreamServiceImpact, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "rank": self.rank,
            "outage_service_id": self.outage_service_id,
            "outage_service_name": self.outage_service_name,
            "outage_service_sector": self.outage_service_sector,
            "baseline_availability": round(self.baseline_availability, 6),
            "city_coverage_after_outage": round(self.city_coverage_after_outage, 6),
            "city_coverage_loss_percentage_points": round(
                self.city_coverage_loss_percentage_points, 4
            ),
            "downstream_affected_count": self.downstream_affected_count,
            "downstream_affected_services": [
                item.to_dict() for item in self.downstream_affected_services
            ],
        }


@dataclass(frozen=True)
class OutageAnalysisReport:
    scenario: str
    baseline_city_coverage: float
    baseline_status: str
    service_count: int
    results: tuple[SingleServiceOutageResult, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "scenario": self.scenario,
            "analysis_method": OUTAGE_ANALYSIS_METHOD,
            "baseline_city_coverage": round(self.baseline_city_coverage, 6),
            "baseline_status": self.baseline_status,
            "service_count": self.service_count,
            "interpretation": (
                "Each service is set to zero availability separately. Results are "
                "deterministic what-if impacts, not outage probabilities or forecasts."
            ),
            "results": [item.to_dict() for item in self.results],
        }


def _topological_order(scenario: Scenario) -> list[str]:
    services = {service.service_id: service for service in scenario.services}
    indegree = {service_id: 0 for service_id in services}
    consumers: dict[str, list[str]] = {service_id: [] for service_id in services}
    for service in scenario.services:
        for dependency in service.dependencies:
            indegree[service.service_id] += 1
            consumers[dependency.service_id].append(service.service_id)

    ready = deque(service.service_id for service in scenario.services if indegree[service.service_id] == 0)
    ordered: list[str] = []
    while ready:
        service_id = ready.popleft()
        ordered.append(service_id)
        for consumer_id in consumers[service_id]:
            indegree[consumer_id] -= 1
            if indegree[consumer_id] == 0:
                ready.append(consumer_id)
    if len(ordered) != len(services):
        cyclic = sorted(service_id for service_id, degree in indegree.items() if degree > 0)
        raise ScenarioError(f"dependency cycle detected involving: {', '.join(cyclic)}")
    return ordered


def _status(coverage: float) -> str:
    if coverage >= 0.9:
        return "healthy"
    if coverage >= 0.6:
        return "degraded"
    return "critical"


def simulate(scenario: Scenario) -> SimulationReport:
    """Resolve dependency impacts and calculate a priority-weighted service score."""
    services = {service.service_id: service for service in scenario.services}
    order = _topological_order(scenario)
    effective: dict[str, float] = {}
    results: dict[str, ServiceResult] = {}

    for service_id in order:
        service = services[service_id]
        availability = service.availability
        impacts: list[DependencyImpact] = []
        for dependency in service.dependencies:
            upstream = effective[dependency.service_id]
            multiplier = min(1.0, upstream / dependency.minimum_availability)
            availability *= multiplier
            impacts.append(DependencyImpact(
                service_id=dependency.service_id,
                upstream_availability=upstream,
                minimum_availability=dependency.minimum_availability,
                multiplier=multiplier,
            ))
        effective[service_id] = availability
        available_capacity = service.capacity * availability
        delivered = min(service.demand, available_capacity)
        coverage = 1.0 if service.demand == 0 else delivered / service.demand
        results[service_id] = ServiceResult(
            service_id=service.service_id,
            name=service.name,
            sector=service.sector,
            unit=service.unit,
            base_availability=service.availability,
            effective_availability=availability,
            available_capacity=available_capacity,
            demand=service.demand,
            delivered=delivered,
            demand_coverage=coverage,
            priority_weight=service.priority_weight,
            status=_status(coverage),
            dependency_impacts=tuple(impacts),
        )

    ordered_results = tuple(results[service_id] for service_id in order)
    total_weight = math.fsum(result.priority_weight for result in ordered_results)
    weighted_coverage = math.fsum(
        result.demand_coverage * result.priority_weight for result in ordered_results
    ) / total_weight
    mean_availability = math.fsum(result.effective_availability for result in ordered_results) / len(ordered_results)
    return SimulationReport(
        scenario=scenario.name,
        services=ordered_results,
        service_count=len(ordered_results),
        mean_availability=mean_availability,
        demand_coverage=weighted_coverage,
        status=_status(weighted_coverage),
    )


def analyze_single_service_outages(scenario: Scenario) -> OutageAnalysisReport:
    """Measure one-at-a-time complete service outages against the scenario baseline.

    This deterministic sensitivity analysis does not estimate outage likelihood,
    recovery time, or real-world consequences.
    """
    baseline = simulate(scenario)
    baseline_by_id = {item.service_id: item for item in baseline.services}
    ranked: list[tuple[float, int, str, SingleServiceOutageResult]] = []

    for outage_service in scenario.services:
        changed_services = tuple(
            replace(service, availability=0.0)
            if service.service_id == outage_service.service_id
            else service
            for service in scenario.services
        )
        outage_scenario = Scenario(name=scenario.name, services=changed_services)
        outage_report = simulate(outage_scenario)
        outage_by_id = {item.service_id: item for item in outage_report.services}

        downstream: list[DownstreamServiceImpact] = []
        for service in outage_report.services:
            if service.service_id == outage_service.service_id:
                continue
            original = baseline_by_id[service.service_id]
            availability_loss = max(
                0.0, original.effective_availability - service.effective_availability
            )
            coverage_loss = max(
                0.0, original.demand_coverage - service.demand_coverage
            )
            if availability_loss > _IMPACT_EPSILON or coverage_loss > _IMPACT_EPSILON:
                downstream.append(DownstreamServiceImpact(
                    service_id=service.service_id,
                    name=service.name,
                    sector=service.sector,
                    unit=service.unit,
                    baseline_availability=original.effective_availability,
                    outage_availability=service.effective_availability,
                    baseline_coverage=original.demand_coverage,
                    outage_coverage=service.demand_coverage,
                    availability_loss_percentage_points=availability_loss * 100.0,
                    coverage_loss_percentage_points=coverage_loss * 100.0,
                ))

        city_coverage_loss = max(
            0.0, baseline.demand_coverage - outage_report.demand_coverage
        )
        result = SingleServiceOutageResult(
            rank=0,
            outage_service_id=outage_service.service_id,
            outage_service_name=outage_service.name,
            outage_service_sector=outage_service.sector,
            baseline_availability=outage_service.availability,
            city_coverage_after_outage=outage_report.demand_coverage,
            city_coverage_loss_percentage_points=city_coverage_loss * 100.0,
            downstream_affected_count=len(downstream),
            downstream_affected_services=tuple(downstream),
        )
        ranked.append((
            city_coverage_loss,
            len(downstream),
            outage_service.service_id,
            result,
        ))

    ranked.sort(key=lambda item: (-item[0], -item[1], item[2]))
    results = tuple(
        replace(item[3], rank=index)
        for index, item in enumerate(ranked, start=1)
    )
    return OutageAnalysisReport(
        scenario=scenario.name,
        baseline_city_coverage=baseline.demand_coverage,
        baseline_status=baseline.status,
        service_count=len(scenario.services),
        results=results,
    )
