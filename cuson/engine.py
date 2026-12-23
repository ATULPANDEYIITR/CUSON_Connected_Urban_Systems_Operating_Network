"""Deterministic dependency-aware urban service simulation."""

from __future__ import annotations

from collections import deque
from dataclasses import asdict, dataclass
import math
from typing import Any

from .models import Scenario, ScenarioError


COVERAGE_METHOD = "priority_weighted_service_average"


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
