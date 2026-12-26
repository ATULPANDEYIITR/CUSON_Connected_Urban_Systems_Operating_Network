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

    def test_recovery_plan_json(self):
        result = self.run_cli(
            "--scenario", ROOT / "scenarios" / "grid-disruption.json",
            "--plan-recovery", "--crews", "2", "--format", "json",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["planning_method"], "greedy_dependency_aware_coverage_gain")
        self.assertEqual(report["available_crews"], 2)
        self.assertEqual(report["planned_service_count"], 1)
        self.assertEqual(report["tasks"][0]["service_id"], "power_grid")
        self.assertEqual(report["tasks"][0]["crews_required"], 2)
        self.assertAlmostEqual(report["total_recovery_hours"], 6.0)

    def test_recovery_plan_text(self):
        result = self.run_cli(
            "--scenario", ROOT / "scenarios" / "water-disruption.json",
            "--plan-recovery",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Recovery plan", result.stdout)
        self.assertIn("greedy ranking", result.stdout)
        self.assertIn("not a proven optimal schedule", result.stdout)

    def test_recovery_analysis_mode_is_mutually_exclusive(self):
        result = self.run_cli("--plan-recovery", "--analyze-outages")
        self.assertEqual(result.returncode, 2)
        self.assertIn("not allowed with argument", result.stderr)

    def test_crews_requires_recovery_mode(self):
        result = self.run_cli("--crews", "3")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--crews requires --plan-recovery", result.stderr)

    def test_insufficient_crews_fails_cleanly(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "crew-shortage.json"
            source.write_text(json.dumps({
                "name": "Crew shortage",
                "services": [{
                    "id": "power", "name": "Power", "sector": "energy",
                    "capacity": 10, "demand": 10, "availability": 0.5,
                    "repair_crews_required": 2,
                    "repair_duration_hours": 3,
                }],
            }), encoding="utf-8")
            result = self.run_cli("--scenario", source, "--plan-recovery", "--crews", "1")
            self.assertEqual(result.returncode, 2)
            self.assertIn("requires 2 repair crews", result.stderr)
            self.assertEqual(result.stdout, "")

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
        self.assertIn("CUSON 1.1.0", version.stdout)

    def test_lists_bundled_scenarios(self):
        result = self.run_cli("--list-scenarios")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("default.json: Connected city baseline (7 services)", result.stdout)
        self.assertIn("grid-disruption.json", result.stdout)
        self.assertIn("water-disruption.json", result.stdout)
        self.assertIn("telecom-disruption.json", result.stdout)

    def test_lists_bundled_scenarios_as_json(self):
        result = self.run_cli("--list-scenarios", "--format", "json")
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["scenario_count"], 4)
        self.assertEqual(
            {item["filename"] for item in payload["scenarios"]},
            {
                "default.json",
                "grid-disruption.json",
                "water-disruption.json",
                "telecom-disruption.json",
            },
        )

    def test_list_scenarios_can_be_written_to_file(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "catalog.txt"
            result = self.run_cli("--list-scenarios", "--output", target)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Wrote scenario catalog", result.stdout)
            self.assertIn("Connected city baseline", target.read_text(encoding="utf-8"))

    def test_lists_scenarios_without_overwriting_bundled_input(self):
        source = ROOT / "scenarios" / "default.json"
        before = source.read_bytes()
        result = self.run_cli("--list-scenarios", "--output", source)
        self.assertEqual(result.returncode, 2)
        self.assertIn("must not overwrite a bundled scenario", result.stderr)
        self.assertEqual(source.read_bytes(), before)

    def test_atomic_json_export_and_input_metadata(self):
        import hashlib

        source = ROOT / "scenarios" / "default.json"
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "reports" / "baseline.json"
            target.parent.mkdir()
            result = self.run_cli(
                "--scenario", source,
                "--format", "json",
                "--include-metadata",
                "--output", target,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Wrote report to", result.stdout)
            payload = json.loads(target.read_text(encoding="utf-8"))
            metadata = payload["run_metadata"]
            self.assertEqual(metadata["application"], "CUSON")
            self.assertEqual(metadata["application_version"], "1.1.0")
            self.assertEqual(metadata["mode"], "simulation")
            self.assertRegex(metadata["generated_at_utc"], r"Z$")
            self.assertEqual(metadata["inputs"][0]["role"], "baseline")
            self.assertEqual(
                metadata["inputs"][0]["sha256"],
                hashlib.sha256(source.read_bytes()).hexdigest(),
            )
            self.assertFalse(list(target.parent.glob("*.tmp")))
            self.assertEqual(payload["scenario"], "Connected city baseline")

    def test_text_export_supports_run_metadata(self):
        result = self.run_cli("--include-metadata")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Run metadata:", result.stdout)
        self.assertIn("SHA-256", result.stdout)
        self.assertIn("CUSON | Connected city baseline", result.stdout)

    def test_comparison_metadata_tracks_both_inputs(self):
        baseline = ROOT / "scenarios" / "default.json"
        candidate = ROOT / "scenarios" / "grid-disruption.json"
        result = self.run_cli(
            "--scenario", baseline,
            "--compare-with", candidate,
            "--format", "json",
            "--include-metadata",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        metadata = payload["run_metadata"]
        self.assertEqual(metadata["mode"], "scenario_comparison")
        self.assertEqual(
            [item["role"] for item in metadata["inputs"]],
            ["baseline", "candidate"],
        )

    def test_output_cannot_overwrite_scenario_input(self):
        source = ROOT / "scenarios" / "default.json"
        before = source.read_bytes()
        result = self.run_cli("--scenario", source, "--output", source)
        self.assertEqual(result.returncode, 2)
        self.assertIn("must not overwrite a scenario input file", result.stderr)
        self.assertEqual(source.read_bytes(), before)
        self.assertEqual(result.stdout, "")

    def test_output_directory_must_exist(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "missing" / "report.json"
            result = self.run_cli("--output", target)
            self.assertEqual(result.returncode, 2)
            self.assertIn("output directory does not exist", result.stderr)

    def test_metadata_is_not_allowed_for_validation_only(self):
        result = self.run_cli("--validate-only", "--include-metadata")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--include-metadata applies", result.stderr)


if __name__ == "__main__":
    unittest.main()
