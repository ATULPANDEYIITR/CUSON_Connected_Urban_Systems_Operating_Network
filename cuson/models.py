"""Validated domain models for the CUSON urban infrastructure simulator."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
import math
import re


ALLOWED_SECTORS = frozenset(
    {"energy", "water", "transport", "telecommunications", "healthcare", "waste", "public_safety"}
)
_ID_PATTERN = re.compile(r"^[a-z][a-z0-9_-]{0,31}$")


class ScenarioError(ValueError):
    """Raised when a scenario is invalid or cannot be simulated safely."""


def _number(value: Any, field: str, *, minimum: float, maximum: float | None = None) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ScenarioError(f"{field} must be a number")
    try:
        number = float(value)
    except (OverflowError, TypeError, ValueError) as exc:
        raise ScenarioError(f"{field} must be a finite number") from exc
    if not math.isfinite(number):
        raise ScenarioError(f"{field} must be finite")
    if number < minimum or (maximum is not None and number > maximum):
        if maximum is None:
            raise ScenarioError(f"{field} must be at least {minimum}")
        raise ScenarioError(f"{field} must be between {minimum} and {maximum}")
    return number


def _identifier(value: Any, field: str) -> str:
    if not isinstance(value, str) or not _ID_PATTERN.fullmatch(value):
        raise ScenarioError(f"{field} must start with a lowercase letter and contain only lowercase letters, digits, '_' or '-' (max 32 characters)")
    return value


@dataclass(frozen=True)
class Dependency:
    service_id: str
    minimum_availability: float = 0.8

    @classmethod
    def from_dict(cls, raw: Any, field: str) -> "Dependency":
        if not isinstance(raw, dict):
            raise ScenarioError(f"{field} must be an object")
        service_id = _identifier(raw.get("service_id"), f"{field}.service_id")
        threshold = _number(raw.get("minimum_availability", 0.8), f"{field}.minimum_availability", minimum=0.01, maximum=1.0)
        return cls(service_id, threshold)


@dataclass(frozen=True)
class UrbanService:
    service_id: str
    name: str
    sector: str
    capacity: float
    demand: float
    availability: float
    dependencies: tuple[Dependency, ...] = ()

    @classmethod
    def from_dict(cls, raw: Any, index: int) -> "UrbanService":
        field = f"services[{index}]"
        if not isinstance(raw, dict):
            raise ScenarioError(f"{field} must be an object")
        service_id = _identifier(raw.get("id"), f"{field}.id")
        name = raw.get("name")
        if not isinstance(name, str) or not name.strip() or len(name.strip()) > 100:
            raise ScenarioError(f"{field}.name must be a non-empty string of at most 100 characters")
        sector = raw.get("sector")
        if not isinstance(sector, str) or sector not in ALLOWED_SECTORS:
            choices = ", ".join(sorted(ALLOWED_SECTORS))
            raise ScenarioError(f"{field}.sector must be one of: {choices}")
        capacity = _number(raw.get("capacity"), f"{field}.capacity", minimum=0.000001)
        demand = _number(raw.get("demand"), f"{field}.demand", minimum=0.0)
        availability = _number(raw.get("availability", 1.0), f"{field}.availability", minimum=0.0, maximum=1.0)
        raw_dependencies = raw.get("dependencies", [])
        if not isinstance(raw_dependencies, list):
            raise ScenarioError(f"{field}.dependencies must be an array")
        dependencies = tuple(Dependency.from_dict(item, f"{field}.dependencies[{dep_index}]") for dep_index, item in enumerate(raw_dependencies))
        dependency_ids = [dependency.service_id for dependency in dependencies]
        if len(dependency_ids) != len(set(dependency_ids)):
            raise ScenarioError(f"{field}.dependencies contains duplicate service IDs")
        if service_id in dependency_ids:
            raise ScenarioError(f"{field}.id cannot depend on itself")
        return cls(service_id, name.strip(), sector, capacity, demand, availability, dependencies)


@dataclass(frozen=True)
class Scenario:
    name: str
    services: tuple[UrbanService, ...]

    @classmethod
    def from_dict(cls, raw: Any) -> "Scenario":
        if not isinstance(raw, dict):
            raise ScenarioError("scenario root must be an object")
        name = raw.get("name")
        if not isinstance(name, str) or not name.strip() or len(name.strip()) > 120:
            raise ScenarioError("name must be a non-empty string of at most 120 characters")
        raw_services = raw.get("services")
        if not isinstance(raw_services, list) or not raw_services:
            raise ScenarioError("services must be a non-empty array")
        if len(raw_services) > 250:
            raise ScenarioError("services cannot contain more than 250 entries")
        services = tuple(UrbanService.from_dict(item, index) for index, item in enumerate(raw_services))
        ids = [service.service_id for service in services]
        if len(ids) != len(set(ids)):
            raise ScenarioError("service IDs must be unique")
        known_ids = set(ids)
        for service in services:
            for dependency in service.dependencies:
                if dependency.service_id not in known_ids:
                    raise ScenarioError(f"service '{service.service_id}' references unknown dependency '{dependency.service_id}'")
        return cls(name.strip(), services)
