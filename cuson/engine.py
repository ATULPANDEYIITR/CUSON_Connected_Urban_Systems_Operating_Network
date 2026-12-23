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


RECOVERY_PLANNING_METHOD = "greedy_dependency_aware_coverage_gain"
_MAX_CREWS = 20


@dataclass(frozen=True)
class RecoveryTask:
    rank: int
    service_id: str
    service_name: str
    sector: str
    start_hour: float
    end_hour: float
    duration_hours: float
    crews_required: int
    assigned_crews: tuple[int, ...]
    prerequisite_service_ids: tuple[str, ...]
    city_coverage_before: float
    city_coverage_after: float
    coverage_gain_percentage_points: float
    gain_per_crew_hour: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "rank": self.rank,
            "service_id": self.service_id,
            "service_name": self.service_name,
            "sector": self.sector,
            "start_hour": round(self.start_hour, 4),
            "end_hour": round(self.end_hour, 4),
            "duration_hours": round(self.duration_hours, 4),
            "crews_required": self.crews_required,
            "assigned_crews": list(self.assigned_crews),
            "prerequisite_service_ids": list(self.prerequisite_service_ids),
            "city_coverage_before": round(self.city_coverage_before, 6),
            "city_coverage_after": round(self.city_coverage_after, 6),
            "coverage_gain_percentage_points": round(self.coverage_gain_percentage_points, 4),
            "gain_per_crew_hour": round(self.gain_per_crew_hour, 4),
        }


@dataclass(frozen=True)
class RecoveryPlanReport:
    scenario: str
    available_crews: int
    baseline_city_coverage: float
    final_city_coverage: float
    total_recovery_hours: float
    planned_service_count: int
    tasks: tuple[RecoveryTask, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "scenario": self.scenario,
            "planning_method": RECOVERY_PLANNING_METHOD,
            "optimality": "greedy_heuristic_not_proven_optimal",
            "available_crews": self.available_crews,
            "baseline_city_coverage": round(self.baseline_city_coverage, 6),
            "final_city_coverage": round(self.final_city_coverage, 6),
            "total_recovery_hours": round(self.total_recovery_hours, 4),
            "planned_service_count": self.planned_service_count,
            "interpretation": (
                "Each explicitly repairable service below 100% independent availability "
                "is restored to 100%. "
                "A service repair can start only after every direct dependency meets "
                "its configured minimum-availability threshold. The deterministic "
                "greedy schedule is a planning "
                "heuristic, not a proven optimal schedule or operational instruction. "
                "Per-task coverage gains are marginal estimates at task start and "
                "must not be added together."
            ),
            "tasks": [item.to_dict() for item in self.tasks],
        }


def plan_recovery(scenario: Scenario, crews: int = 2) -> RecoveryPlanReport:
    """Build a deterministic, dependency-aware repair schedule with limited crews."""
    if isinstance(crews, bool) or not isinstance(crews, int) or not 1 <= crews <= _MAX_CREWS:
        raise ScenarioError(f"crews must be an integer between 1 and {_MAX_CREWS}")

    baseline_report = simulate(scenario)
    services = {service.service_id: service for service in scenario.services}
    damaged_ids = {
        service.service_id for service in scenario.services
        if service.repair_duration_hours is not None
        and service.availability < 1.0 - _IMPACT_EPSILON
    }
    for service_id in sorted(damaged_ids):
        required = services[service_id].repair_crews_required
        if required > crews:
            raise ScenarioError(
                f"service '{service_id}' requires {required} repair crews, "
                f"but the plan provides only {crews}"
            )

    current_availability = {
        service.service_id: service.availability for service in scenario.services
    }
    started: set[str] = set()
    running: list[tuple[float, str, tuple[int, ...]]] = []
    planned: list[RecoveryTask] = []
    current_hour = 0.0

    while len(started) < len(damaged_ids) or running:
        current_scenario = Scenario(
            name=scenario.name,
            services=tuple(
                replace(service, availability=current_availability[service.service_id])
                for service in scenario.services
            ),
        )
        current_report = simulate(current_scenario)
        effective_by_id = {
            item.service_id: item.effective_availability
            for item in current_report.services
        }
        occupied_crews = {crew_id for _, _, crew_ids in running for crew_id in crew_ids}
        free_crews = [crew_id for crew_id in range(1, crews + 1) if crew_id not in occupied_crews]

        candidates: list[tuple[float, float, float, str, Any, float]] = []
        for service_id in damaged_ids - started:
            service = services[service_id]
            prerequisites = tuple(dep.service_id for dep in service.dependencies)
            if any(
                effective_by_id[dependency.service_id]
                < dependency.minimum_availability - _IMPACT_EPSILON
                for dependency in service.dependencies
            ):
                continue
            candidate_scenario = Scenario(
                name=scenario.name,
                services=tuple(
                    replace(
                        item,
                        availability=1.0 if item.service_id == service_id
                        else current_availability[item.service_id],
                    )
                    for item in scenario.services
                ),
            )
            candidate_report = simulate(candidate_scenario)
            gain = max(0.0, candidate_report.demand_coverage - current_report.demand_coverage) * 100.0
            duration = service.repair_duration_hours
            assert duration is not None
            effort = duration * service.repair_crews_required
            efficiency = gain / effort
            candidates.append((efficiency, gain, service.priority_weight, service_id, service, current_report.demand_coverage))

        candidates.sort(key=lambda item: (-item[0], -item[1], -item[2], item[3]))
        for efficiency, gain, _, service_id, service, coverage_before in candidates:
            required = service.repair_crews_required
            if required > len(free_crews):
                continue
            assigned = tuple(free_crews[:required])
            del free_crews[:required]
            candidate_scenario = Scenario(
                name=scenario.name,
                services=tuple(
                    replace(
                        item,
                        availability=1.0 if item.service_id == service_id
                        else current_availability[item.service_id],
                    )
                    for item in scenario.services
                ),
            )
            coverage_after = simulate(candidate_scenario).demand_coverage
            task = RecoveryTask(
                rank=0,
                service_id=service_id,
                service_name=service.name,
                sector=service.sector,
                start_hour=current_hour,
                end_hour=current_hour + duration,
                duration_hours=duration,
                crews_required=required,
                assigned_crews=assigned,
                prerequisite_service_ids=tuple(dep.service_id for dep in service.dependencies),
                city_coverage_before=coverage_before,
                city_coverage_after=coverage_after,
                coverage_gain_percentage_points=gain,
                gain_per_crew_hour=efficiency,
            )
            planned.append(task)
            running.append((task.end_hour, service_id, assigned))
            started.add(service_id)

        if not running:
            if len(started) == len(damaged_ids):
                break
            unscheduled = sorted(damaged_ids - started)
            raise ScenarioError(
                "recovery planner could not schedule remaining services; configure "
                "repair_duration_hours for unavailable upstream dependencies: "
                + ", ".join(unscheduled)
            )

        next_completion = min(item[0] for item in running)
        completing = [
            item for item in running
            if math.isclose(item[0], next_completion, rel_tol=0.0, abs_tol=_IMPACT_EPSILON)
        ]
        for _, service_id, _ in completing:
            current_availability[service_id] = 1.0
        running = [item for item in running if item not in completing]
        current_hour = next_completion

    final_scenario = Scenario(
        name=scenario.name,
        services=tuple(
            replace(service, availability=current_availability[service.service_id])
            for service in scenario.services
        ),
    )
    final_report = simulate(final_scenario)
    ordered_tasks = sorted(planned, key=lambda item: (item.start_hour, item.end_hour, item.service_id))
    ranked_tasks = tuple(replace(task, rank=index) for index, task in enumerate(ordered_tasks, start=1))
    total_hours = max((task.end_hour for task in ranked_tasks), default=0.0)
    return RecoveryPlanReport(
        scenario=scenario.name,
        available_crews=crews,
        baseline_city_coverage=baseline_report.demand_coverage,
        final_city_coverage=final_report.demand_coverage,
        total_recovery_hours=total_hours,
        planned_service_count=len(ranked_tasks),
        tasks=ranked_tasks,
    )
