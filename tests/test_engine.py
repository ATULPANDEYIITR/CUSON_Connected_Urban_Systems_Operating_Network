"""Unit tests for CUSON validation and cascade calculations."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from cuson.engine import simulate
from cuson.io import load_scenario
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

    def test_reads_json_and_reports_parse_error(self):
        with tempfile.TemporaryDirectory() as directory:
            good = Path(directory) / "good.json"
            good.write_text(json.dumps(self._payload()), encoding="utf-8")
            self.assertEqual(load_scenario(good).name, "Test city")
            bad = Path(directory) / "bad.json"
            bad.write_text("{broken", encoding="utf-8")
            with self.assertRaisesRegex(ScenarioError, "invalid JSON"):
                load_scenario(bad)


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


if __name__ == "__main__":
    unittest.main()
