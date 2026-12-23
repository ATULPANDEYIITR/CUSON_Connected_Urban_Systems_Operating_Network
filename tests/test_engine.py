"""Unit tests for CUSON validation, simulation, and outage analysis."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from cuson.engine import (
    COVERAGE_METHOD,
    OUTAGE_ANALYSIS_METHOD,
    analyze_single_service_outages,
    plan_recovery,
    simulate,
)
from cuson.io import MAX_SCENARIO_BYTES, load_scenario
from cuson.models import Scenario, ScenarioError

ROOT = Path(__file__).resolve().parents[1]


class ScenarioValidationTests(unittest.TestCase):
    def _payload(self):
        return {
            "name": "Test city",
            "services": [
                {"id": "power", "name": "Power", "sector": "energy", "capacity": 100, "demand": 80, "availability": 1.0},
                {"id": "water", "name": "Water", "sector": "water", "capacity": 100, "demand": 80, "availability": 1.0,
                 "dependencies": [{"service_id": "power", "minimum_availability": 0.8}]},
            ],
        }

    def test_rejects_empty_scenario(self):
        with self.assertRaisesRegex(ScenarioError, "non-empty array"):
            Scenario.from_dict({"name": "Empty", "services": []})

    def test_rejects_duplicate_ids(self):
        payload = self._payload()
        payload["services"].append(dict(payload["services"][0]))
        with self.assertRaisesRegex(ScenarioError, "unique"):
            Scenario.from_dict(payload)

    def test_rejects_unknown_dependency(self):
        payload = self._payload()
        payload["services"][1]["dependencies"][0]["service_id"] = "missing"
        with self.assertRaisesRegex(ScenarioError, "unknown dependency"):
            Scenario.from_dict(payload)

    def test_rejects_invalid_numbers(self):
        for invalid in (True, float("nan"), float("inf"), -0.1, 1.1, 10 ** 10000):
            payload = self._payload()
            payload["services"][0]["availability"] = invalid
            with self.subTest(value_type=type(invalid).__name__):
                with self.assertRaises(ScenarioError):
                    Scenario.from_dict(payload)

    def test_rejects_invalid_priority_weights(self):
        for invalid in (True, 0, -1, 100.01, float("nan"), float("inf")):
            payload = self._payload()
            payload["services"][0]["priority_weight"] = invalid
            with self.subTest(value=invalid):
                with self.assertRaises(ScenarioError):
                    Scenario.from_dict(payload)

    def test_rejects_cycles(self):
        payload = self._payload()
        payload["services"][0]["dependencies"] = [{"service_id": "water", "minimum_availability": 0.8}]
        with self.assertRaisesRegex(ScenarioError, "cycle"):
            simulate(Scenario.from_dict(payload))

    def test_rejects_duplicate_dependency(self):
        payload = self._payload()
        payload["services"][1]["dependencies"].append({"service_id": "power", "minimum_availability": 0.7})
        with self.assertRaisesRegex(ScenarioError, "duplicate"):
            Scenario.from_dict(payload)

    def test_rejects_non_string_sector_as_validation_error(self):
        payload = self._payload()
        payload["services"][0]["sector"] = ["energy"]
        with self.assertRaisesRegex(ScenarioError, "sector must be one of"):
            Scenario.from_dict(payload)

    def test_rejects_unknown_fields(self):
        payload = self._payload()
        payload["unexpected"] = "ignored fields are dangerous"
        with self.assertRaisesRegex(ScenarioError, "unsupported field"):
            Scenario.from_dict(payload)

        payload = self._payload()
        payload["services"][0]["unrecognized"] = True
        with self.assertRaisesRegex(ScenarioError, "unsupported field"):
            Scenario.from_dict(payload)

        payload = self._payload()
        payload["services"][1]["dependencies"][0]["mode"] = "optional"
        with self.assertRaisesRegex(ScenarioError, "unsupported field"):
            Scenario.from_dict(payload)

    def test_rejects_control_characters_in_display_names(self):
        payload = self._payload()
        payload["name"] = "City" + chr(10) + "System"
        with self.assertRaisesRegex(ScenarioError, "control characters"):
            Scenario.from_dict(payload)

        payload = self._payload()
        payload["services"][0]["name"] = "Power" + chr(27) + "[31m"
        with self.assertRaisesRegex(ScenarioError, "control characters"):
            Scenario.from_dict(payload)

    def test_reads_json_and_reports_parse_error(self):
        with tempfile.TemporaryDirectory() as directory:
            good = Path(directory) / "good.json"
            good.write_text(json.dumps(self._payload()), encoding="utf-8")
            self.assertEqual(load_scenario(good).name, "Test city")
            bad = Path(directory) / "bad.json"
            bad.write_text("{broken", encoding="utf-8")
            with self.assertRaisesRegex(ScenarioError, "invalid JSON"):
                load_scenario(bad)

    def test_rejects_duplicate_json_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "duplicate.json"
            source.write_text('{"name":"First","name":"Second","services":[]}', encoding="utf-8")
            with self.assertRaisesRegex(ScenarioError, "duplicate JSON object key"):
                load_scenario(source)

    def test_rejects_non_standard_json_constants(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "constant.json"
            source.write_text(
                '{"name":"Bad number","services":[{"id":"power","name":"Power","sector":"energy","capacity":10,"demand":1,"availability":NaN}]}',
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ScenarioError, "non-standard JSON numeric constant"):
                load_scenario(source)

    def test_rejects_oversized_and_non_utf8_files(self):
        with tempfile.TemporaryDirectory() as directory:
            oversized = Path(directory) / "large.json"
            oversized.write_bytes(b" " * (MAX_SCENARIO_BYTES + 1))
            with self.assertRaisesRegex(ScenarioError, "size limit"):
                load_scenario(oversized)

            invalid_encoding = Path(directory) / "invalid-utf8.json"
            invalid_encoding.write_bytes(bytes([255, 254]))
            with self.assertRaisesRegex(ScenarioError, "valid UTF-8"):
                load_scenario(invalid_encoding)


class SimulationTests(unittest.TestCase):
    def test_dependency_disruption_cascades(self):
        payload = {
            "name": "Power failure",
            "services": [
                {"id": "power", "name": "Power", "sector": "energy", "capacity": 100, "demand": 100, "availability": 0.4},
                {"id": "water", "name": "Water", "sector": "water", "capacity": 100, "demand": 100, "availability": 1.0,
                 "dependencies": [{"service_id": "power", "minimum_availability": 0.8}]},
            ],
        }
        report = simulate(Scenario.from_dict(payload))
        by_id = {service.service_id: service for service in report.services}
        self.assertAlmostEqual(by_id["water"].effective_availability, 0.5)
        self.assertAlmostEqual(report.demand_coverage, 0.45)
        self.assertEqual(report.status, "critical")

    def test_zero_demand_is_fully_covered(self):
        payload = {"name": "No demand", "services": [
            {"id": "power", "name": "Power", "sector": "energy", "capacity": 10, "demand": 0, "availability": 0.1}
        ]}
        report = simulate(Scenario.from_dict(payload))
        self.assertEqual(report.services[0].demand_coverage, 1.0)
        self.assertEqual(report.demand_coverage, 1.0)

    def test_coverage_averages_service_ratios_not_incompatible_units(self):
        payload = {"name": "Mixed units", "services": [
            {"id": "power", "name": "Power", "sector": "energy", "capacity": 50, "demand": 100, "availability": 1.0, "unit": "MW"},
            {"id": "water", "name": "Water", "sector": "water", "capacity": 10000, "demand": 10000, "availability": 1.0, "unit": "ML/day"},
        ]}
        report = simulate(Scenario.from_dict(payload))
        self.assertAlmostEqual(report.demand_coverage, 0.75)
        self.assertEqual(report.to_dict()["coverage_method"], COVERAGE_METHOD)
        self.assertEqual(report.services[0].unit, "MW")
        self.assertEqual(report.services[1].unit, "ML/day")

    def test_priority_weights_change_aggregate_score(self):
        payload = {"name": "Weighted services", "services": [
            {"id": "power", "name": "Power", "sector": "energy", "capacity": 50, "demand": 100, "availability": 1.0, "priority_weight": 3.0},
            {"id": "water", "name": "Water", "sector": "water", "capacity": 100, "demand": 100, "availability": 1.0, "priority_weight": 1.0},
        ]}
        report = simulate(Scenario.from_dict(payload))
        self.assertAlmostEqual(report.demand_coverage, 0.625)
        self.assertEqual(report.services[0].priority_weight, 3.0)

    def test_water_disruption_cascades_into_healthcare_and_waste(self):
        report = simulate(load_scenario(ROOT / "scenarios" / "water-disruption.json"))
        by_id = {service.service_id: service for service in report.services}
        self.assertLess(by_id["healthcare_network"].effective_availability, 0.5)
        self.assertLess(by_id["waste_services"].effective_availability, 0.5)
        self.assertEqual(report.status, "degraded")

    def test_telecom_disruption_cascades_into_transport_and_emergency_response(self):
        report = simulate(load_scenario(ROOT / "scenarios" / "telecom-disruption.json"))
        by_id = {service.service_id: service for service in report.services}
        self.assertLess(by_id["public_transport"].effective_availability, 0.3)
        self.assertLess(by_id["emergency_response"].effective_availability, 0.1)
        self.assertEqual(report.status, "critical")

    def test_report_is_deterministic_and_topologically_ordered(self):
        scenario = load_scenario(ROOT / "scenarios" / "default.json")
        first = simulate(scenario).to_dict()
        second = simulate(scenario).to_dict()
        self.assertEqual(first, second)
        ids = [item["service_id"] for item in first["services"]]
        self.assertLess(ids.index("power_grid"), ids.index("healthcare_network"))

    def test_default_and_disruption_scenarios_have_expected_direction(self):
        baseline = simulate(load_scenario(ROOT / "scenarios" / "default.json"))
        disrupted = simulate(load_scenario(ROOT / "scenarios" / "grid-disruption.json"))
        self.assertGreater(baseline.demand_coverage, disrupted.demand_coverage)
        self.assertLess(disrupted.mean_availability, baseline.mean_availability)


class OutageAnalysisTests(unittest.TestCase):
    def _chain_scenario(self):
        return Scenario.from_dict({
            "name": "Chain network",
            "services": [
                {"id": "power", "name": "Power", "sector": "energy", "capacity": 100, "demand": 100},
                {"id": "water", "name": "Water", "sector": "water", "capacity": 100, "demand": 100,
                 "dependencies": [{"service_id": "power", "minimum_availability": 1.0}]},
                {"id": "hospital", "name": "Hospital", "sector": "healthcare", "capacity": 100, "demand": 100,
                 "dependencies": [{"service_id": "water", "minimum_availability": 1.0}]},
                {"id": "transit", "name": "Transit", "sector": "transport", "capacity": 100, "demand": 100},
            ],
        })

    def test_ranks_outages_by_city_coverage_loss_and_downstream_effects(self):
        report = analyze_single_service_outages(self._chain_scenario())
        self.assertEqual(report.to_dict()["analysis_method"], OUTAGE_ANALYSIS_METHOD)
        self.assertAlmostEqual(report.baseline_city_coverage, 1.0)
        self.assertEqual(report.results[0].outage_service_id, "power")
        self.assertAlmostEqual(report.results[0].city_coverage_loss_percentage_points, 75.0)
        self.assertEqual(
            {item.service_id for item in report.results[0].downstream_affected_services},
            {"water", "hospital"},
        )
        self.assertEqual(report.results[1].outage_service_id, "water")
        self.assertAlmostEqual(report.results[1].city_coverage_loss_percentage_points, 50.0)

    def test_outage_analysis_does_not_mutate_input_scenario(self):
        scenario = self._chain_scenario()
        original = tuple(service.availability for service in scenario.services)
        analyze_single_service_outages(scenario)
        self.assertEqual(tuple(service.availability for service in scenario.services), original)

    def test_already_unavailable_service_has_zero_additional_impact(self):
        scenario = Scenario.from_dict({
            "name": "Existing outage",
            "services": [
                {"id": "power", "name": "Power", "sector": "energy", "capacity": 100, "demand": 100, "availability": 0.0},
                {"id": "water", "name": "Water", "sector": "water", "capacity": 100, "demand": 100,
                 "dependencies": [{"service_id": "power", "minimum_availability": 1.0}]},
            ],
        })
        report = analyze_single_service_outages(scenario)
        power_result = next(item for item in report.results if item.outage_service_id == "power")
        self.assertAlmostEqual(power_result.city_coverage_loss_percentage_points, 0.0)
        self.assertEqual(power_result.downstream_affected_count, 0)

    def test_analysis_order_is_deterministic(self):
        scenario = self._chain_scenario()
        first = analyze_single_service_outages(scenario).to_dict()
        second = analyze_single_service_outages(scenario).to_dict()
        self.assertEqual(first, second)





class RecoveryPlanningTests(unittest.TestCase):
    def _chain_scenario(self):
        return Scenario.from_dict({
            "name": "Recovery chain",
            "services": [
                {"id": "power", "name": "Power", "sector": "energy",
                 "capacity": 100, "demand": 100, "availability": 0.5,
                 "repair_duration_hours": 2},
                {"id": "water", "name": "Water", "sector": "water",
                 "capacity": 100, "demand": 100, "availability": 0.5,
                 "repair_duration_hours": 3,
                 "dependencies": [{"service_id": "power", "minimum_availability": 1.0}]},
                {"id": "hospital", "name": "Hospital", "sector": "healthcare",
                 "capacity": 100, "demand": 100, "availability": 0.5,
                 "repair_duration_hours": 1,
                 "dependencies": [{"service_id": "water", "minimum_availability": 1.0}]},
                {"id": "transit", "name": "Transit", "sector": "transport",
                 "capacity": 100, "demand": 100, "availability": 0.5,
                 "repair_duration_hours": 2},
            ],
        })

    def test_schedules_dependencies_and_independent_work_concurrently(self):
        report = plan_recovery(self._chain_scenario(), crews=2)
        by_id = {item.service_id: item for item in report.tasks}
        self.assertEqual(report.planned_service_count, 4)
        self.assertAlmostEqual(report.total_recovery_hours, 6.0)
        self.assertAlmostEqual(report.final_city_coverage, 1.0)
        self.assertEqual(by_id["power"].start_hour, 0.0)
        self.assertEqual(by_id["transit"].start_hour, 0.0)
        self.assertEqual(by_id["water"].start_hour, 2.0)
        self.assertEqual(by_id["hospital"].start_hour, 5.0)
        self.assertLessEqual(by_id["power"].end_hour, by_id["water"].start_hour)
        self.assertLessEqual(by_id["water"].end_hour, by_id["hospital"].start_hour)

    def test_never_assigns_more_crews_than_available(self):
        report = plan_recovery(self._chain_scenario(), crews=2)
        events = []
        for task in report.tasks:
            events.append((task.start_hour, 1, task.crews_required))
            events.append((task.end_hour, 0, -task.crews_required))
            self.assertEqual(len(task.assigned_crews), task.crews_required)
            self.assertTrue(all(1 <= crew <= 2 for crew in task.assigned_crews))
        active = 0
        for _, _, change in sorted(events, key=lambda item: (item[0], item[1])):
            active += change
            self.assertLessEqual(active, 2)

    def test_plan_is_deterministic_and_does_not_mutate_scenario(self):
        scenario = self._chain_scenario()
        original = tuple(service.availability for service in scenario.services)
        first = plan_recovery(scenario, crews=2).to_dict()
        second = plan_recovery(scenario, crews=2).to_dict()
        self.assertEqual(first, second)
        self.assertEqual(tuple(service.availability for service in scenario.services), original)
        self.assertEqual(first["planning_method"], "greedy_dependency_aware_coverage_gain")
        self.assertEqual(first["optimality"], "greedy_heuristic_not_proven_optimal")

    def test_already_healthy_scenario_has_empty_zero_hour_plan(self):
        scenario = load_scenario(ROOT / "scenarios" / "default.json")
        report = plan_recovery(scenario, crews=2)
        self.assertEqual(report.tasks, ())
        self.assertEqual(report.planned_service_count, 0)
        self.assertEqual(report.total_recovery_hours, 0.0)
        self.assertAlmostEqual(report.final_city_coverage, report.baseline_city_coverage)

    def test_rejects_insufficient_repair_crews(self):
        scenario = Scenario.from_dict({
            "name": "Crew shortage",
            "services": [{
                "id": "power", "name": "Power", "sector": "energy",
                "capacity": 10, "demand": 10, "availability": 0.0,
                "repair_crews_required": 2,
                "repair_duration_hours": 2,
            }],
        })
        with self.assertRaisesRegex(ScenarioError, "requires 2 repair crews"):
            plan_recovery(scenario, crews=1)

    def test_rejects_invalid_crew_count(self):
        scenario = self._chain_scenario()
        for invalid in (True, 0, -1, 21, 1.5):
            with self.subTest(crews=invalid):
                with self.assertRaisesRegex(ScenarioError, "crews must be an integer"):
                    plan_recovery(scenario, crews=invalid)

    def test_dependency_must_be_effectively_restored_before_dependent_repair(self):
        scenario = Scenario.from_dict({
            "name": "Effective dependency gate",
            "services": [
                {"id": "power", "name": "Power", "sector": "energy",
                 "capacity": 100, "demand": 100, "availability": 0.5,
                 "repair_duration_hours": 2},
                {"id": "relay", "name": "Relay", "sector": "telecommunications",
                 "capacity": 100, "demand": 100, "availability": 1.0,
                 "dependencies": [{"service_id": "power", "minimum_availability": 1.0}]},
                {"id": "hospital", "name": "Hospital", "sector": "healthcare",
                 "capacity": 100, "demand": 100, "availability": 0.5,
                 "repair_duration_hours": 1,
                 "dependencies": [{"service_id": "relay", "minimum_availability": 1.0}]},
            ],
        })
        report = plan_recovery(scenario, crews=1)
        by_id = {item.service_id: item for item in report.tasks}
        self.assertEqual(by_id["power"].start_hour, 0.0)
        self.assertEqual(by_id["hospital"].start_hour, 2.0)
        self.assertLessEqual(by_id["power"].end_hour, by_id["hospital"].start_hour)

    def test_dependency_threshold_allows_repair_before_dependency_reaches_one(self):
        scenario = Scenario.from_dict({
            "name": "Dependency threshold is sufficient",
            "services": [
                {"id": "power", "name": "Power", "sector": "energy",
                 "capacity": 100, "demand": 100, "availability": 0.9},
                {"id": "water", "name": "Water", "sector": "water",
                 "capacity": 100, "demand": 100, "availability": 0.5,
                 "repair_duration_hours": 2,
                 "dependencies": [{"service_id": "power", "minimum_availability": 0.8}]},
            ],
        })
        report = plan_recovery(scenario, crews=1)
        water_task = next(item for item in report.tasks if item.service_id == "water")
        self.assertEqual(water_task.start_hour, 0.0)
        self.assertAlmostEqual(report.final_city_coverage, 0.95)

    def test_repair_crews_cannot_be_configured_without_repair_duration(self):
        payload = {
            "name": "Incomplete repair metadata",
            "services": [{
                "id": "power", "name": "Power", "sector": "energy",
                "capacity": 10, "demand": 10, "availability": 0.5,
                "repair_crews_required": 2,
            }],
        }
        with self.assertRaisesRegex(ScenarioError, "requires repair_duration_hours"):
            Scenario.from_dict(payload)

    def test_rejects_invalid_repair_metadata(self):
        for field, value in (
            ("repair_duration_hours", 0),
            ("repair_duration_hours", 721),
            ("repair_crews_required", 0),
            ("repair_crews_required", 21),
            ("repair_crews_required", True),
        ):
            payload = {
                "name": "Bad repair metadata",
                "services": [{
                    "id": "power", "name": "Power", "sector": "energy",
                    "capacity": 10, "demand": 10, "availability": 0.5,
                    field: value,
                }],
            }
            with self.subTest(field=field, value=value):
                with self.assertRaises(ScenarioError):
                    Scenario.from_dict(payload)


if __name__ == "__main__":
    unittest.main()
