"""CLI integration tests."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class CliTests(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, str(ROOT / "main.py"), *map(str, args)],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )

    def test_default_json_output(self):
        result = self.run_cli("--format", "json")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["scenario"], "Connected city baseline")
        self.assertEqual(report["service_count"], 7)
        self.assertEqual(report["coverage_method"], "priority_weighted_service_average")

    def test_custom_scenario_output(self):
        result = self.run_cli("--scenario", ROOT / "scenarios" / "grid-disruption.json", "--format", "json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["scenario"], "Regional power disruption")

    def test_water_and_telecom_scenarios(self):
        water = self.run_cli("--scenario", ROOT / "scenarios" / "water-disruption.json", "--format", "json")
        telecom = self.run_cli("--scenario", ROOT / "scenarios" / "telecom-disruption.json", "--format", "json")
        self.assertEqual(water.returncode, 0, water.stderr)
        self.assertEqual(telecom.returncode, 0, telecom.stderr)
        self.assertEqual(json.loads(water.stdout)["scenario"], "Regional water shortage")
        self.assertEqual(json.loads(telecom.stdout)["scenario"], "Telecommunications network outage")

    def test_validate_only(self):
        result = self.run_cli("--validate-only")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Scenario valid: Connected city baseline (7 services).", result.stdout)
        self.assertNotIn('"services"', result.stdout)

    def test_outage_analysis_json(self):
        result = self.run_cli("--analyze-outages", "--format", "json")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["analysis_method"], "single_service_complete_outage")
        self.assertEqual(report["service_count"], 7)
        self.assertEqual(len(report["results"]), 7)
        self.assertEqual(report["results"][0]["rank"], 1)
        self.assertIn("downstream_affected_services", report["results"][0])

    def test_outage_analysis_text(self):
        result = self.run_cli("--analyze-outages")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Single-service outage analysis", result.stdout)
        self.assertIn("not an outage probability or forecast", result.stdout)

    def test_analysis_modes_are_mutually_exclusive(self):
        result = self.run_cli("--validate-only", "--analyze-outages")
        self.assertEqual(result.returncode, 2)
        self.assertIn("not allowed with argument", result.stderr)

    def test_invalid_scenario_fails_cleanly(self):
        result = self.run_cli("--scenario", ROOT / "scenarios" / "missing.json")
        self.assertEqual(result.returncode, 2)
        self.assertIn("CUSON error:", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_unknown_scenario_fields_fail_cleanly(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "unknown.json"
            source.write_text(
                json.dumps({"name": "Unknown field", "services": [], "hidden": True}),
                encoding="utf-8",
            )
            result = self.run_cli("--scenario", source)
            self.assertEqual(result.returncode, 2)
            self.assertIn("unsupported field", result.stderr)
            self.assertEqual(result.stdout, "")

    def test_help_and_version(self):
        self.assertEqual(self.run_cli("--help").returncode, 0)
        version = self.run_cli("--version")
        self.assertEqual(version.returncode, 0)
        self.assertIn("CUSON 1.0.0", version.stdout)


if __name__ == "__main__":
    unittest.main()
