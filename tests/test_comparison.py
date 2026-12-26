"""Tests for scenario-to-scenario comparison."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from cuson.comparison import COMPARISON_METHOD, compare_scenarios
from cuson.models import Scenario


ROOT = Path(__file__).resolve().parents[1]


def scenarios():
    baseline = Scenario.from_dict({
        "name": "Reference city",
        "services": [
            {
                "id": "power",
                "name": "Electricity",
                "sector": "energy",
                "unit": "MW",
                "capacity": 100,
                "demand": 100,
                "availability": 0.5,
            },
            {
                "id": "water",
                "name": "Water",
                "sector": "water",
                "unit": "ML/day",
                "capacity": 200,
                "demand": 100,
                "availability": 0.9,
                "dependencies": [{"service_id": "power", "minimum_availability": 0.8}],
            },
            {
                "id": "waste",
                "name": "Waste",
                "sector": "waste",
                "capacity": 100,
                "demand": 100,
            },
        ],
    })
    candidate = Scenario.from_dict({
        "name": "Proposed intervention",
        "services": [
            {
                "id": "power",
                "name": "Electricity",
                "sector": "energy",
                "unit": "MW",
                "capacity": 100,
                "demand": 100,
                "availability": 1.0,
            },
            {
                "id": "water",
                "name": "Water",
                "sector": "water",
                "unit": "litres/second",
                "capacity": 200,
                "demand": 100,
                "availability": 0.3,
                "dependencies": [{"service_id": "power", "minimum_availability": 0.8}],
            },
            {
                "id": "telecom",
                "name": "Telecommunications",
                "sector": "telecommunications",
                "capacity": 100,
                "demand": 100,
                "availability": 0.75,
            },
        ],
    })
    return baseline, candidate


class ScenarioComparisonTests(unittest.TestCase):
    def test_compares_city_and_service_metrics(self):
        baseline, candidate = scenarios()
        report = compare_scenarios(baseline, candidate)
        payload = report.to_dict()

        self.assertEqual(payload["comparison_method"], COMPARISON_METHOD)
        self.assertEqual(payload["baseline_scenario"], "Reference city")
        self.assertEqual(payload["candidate_scenario"], "Proposed intervention")
        self.assertEqual(payload["added_service_ids"], ["telecom"])
        self.assertEqual(payload["removed_service_ids"], ["waste"])
        self.assertGreater(payload["city_coverage_change_percentage_points"], 0)
        self.assertEqual(
            payload["change_counts"],
            {
                "improved": 1,
                "regressed": 1,
                "availability_changed": 0,
                "added": 1,
                "removed": 1,
                "unchanged": 0,
            },
        )

        by_id = {item["service_id"]: item for item in payload["services"]}
        self.assertEqual(by_id["power"]["change_type"], "improved")
        self.assertAlmostEqual(
            by_id["power"]["coverage_change_percentage_points"], 50.0
        )
        self.assertEqual(by_id["water"]["change_type"], "regressed")
        self.assertAlmostEqual(
            by_id["water"]["coverage_change_percentage_points"], -40.0
        )
        self.assertEqual(by_id["water"]["baseline_unit"], "ML/day")
        self.assertEqual(by_id["water"]["candidate_unit"], "litres/second")
        self.assertIsNone(by_id["telecom"]["coverage_change_percentage_points"])
        self.assertIsNone(by_id["waste"]["coverage_change_percentage_points"])

    def test_identical_scenarios_have_zero_deltas(self):
        baseline, _ = scenarios()
        report = compare_scenarios(baseline, baseline).to_dict()
        self.assertEqual(report["city_coverage_change_percentage_points"], 0.0)
        self.assertEqual(report["mean_availability_change_percentage_points"], 0.0)
        self.assertEqual(report["change_counts"]["unchanged"], 3)
        self.assertEqual(report["added_service_ids"], [])
        self.assertEqual(report["removed_service_ids"], [])

    def test_comparison_does_not_mutate_inputs(self):
        baseline, candidate = scenarios()
        baseline_availability = [item.availability for item in baseline.services]
        candidate_availability = [item.availability for item in candidate.services]
        compare_scenarios(baseline, candidate)
        self.assertEqual(
            [item.availability for item in baseline.services], baseline_availability
        )
        self.assertEqual(
            [item.availability for item in candidate.services], candidate_availability
        )

    def test_identifies_availability_change_when_coverage_is_unchanged(self):
        baseline = Scenario.from_dict({
            "name": "High spare capacity",
            "services": [{
                "id": "power",
                "name": "Power",
                "sector": "energy",
                "capacity": 200,
                "demand": 50,
                "availability": 0.5,
            }],
        })
        candidate = Scenario.from_dict({
            "name": "More available capacity",
            "services": [{
                "id": "power",
                "name": "Power",
                "sector": "energy",
                "capacity": 200,
                "demand": 50,
                "availability": 0.8,
            }],
        })
        report = compare_scenarios(baseline, candidate).to_dict()
        self.assertEqual(report["change_counts"]["availability_changed"], 1)
        self.assertEqual(report["services"][0]["coverage_change_percentage_points"], 0.0)
        self.assertAlmostEqual(
            report["services"][0]["effective_availability_change_percentage_points"],
            30.0,
        )

    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, str(ROOT / "main.py"), *map(str, args)],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )

    def test_cli_json_comparison(self):
        result = self.run_cli(
            "--scenario", ROOT / "scenarios" / "default.json",
            "--compare-with", ROOT / "scenarios" / "grid-disruption.json",
            "--format", "json",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["comparison_method"], COMPARISON_METHOD)
        self.assertEqual(report["baseline_scenario"], "Connected city baseline")
        self.assertEqual(report["candidate_scenario"], "Regional power disruption")
        self.assertEqual(report["baseline_service_count"], 7)
        self.assertEqual(report["candidate_service_count"], 7)

    def test_cli_text_comparison(self):
        result = self.run_cli(
            "--scenario", ROOT / "scenarios" / "default.json",
            "--compare-with", ROOT / "scenarios" / "water-disruption.json",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Scenario comparison", result.stdout)
        self.assertIn("percentage points", result.stdout)
        self.assertIn("not a forecast", result.stdout)

    def test_cli_comparison_modes_are_mutually_exclusive(self):
        result = self.run_cli("--compare-with", "scenarios/grid-disruption.json", "--analyze-outages")
        self.assertEqual(result.returncode, 2)
        self.assertIn("not allowed with argument", result.stderr)

    def test_cli_invalid_candidate_fails_without_partial_output(self):
        result = self.run_cli(
            "--scenario", ROOT / "scenarios" / "default.json",
            "--compare-with", ROOT / "scenarios" / "missing.json",
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("CUSON error:", result.stderr)
        self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
