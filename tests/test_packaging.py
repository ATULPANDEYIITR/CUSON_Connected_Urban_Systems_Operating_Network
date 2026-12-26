"""Tests that package data stays complete and installable."""

from __future__ import annotations

from pathlib import Path
import unittest
from unittest.mock import patch

from cuson.io import (
    _PACKAGED_SCENARIOS,
    default_scenario_path,
    list_available_scenarios,
    load_scenario,
)


ROOT = Path(__file__).resolve().parents[1]


class PackageDataTests(unittest.TestCase):
    def test_packaged_scenarios_match_repository_examples(self):
        source_directory = ROOT / "scenarios"
        packaged_directory = _PACKAGED_SCENARIOS
        source_files = sorted(path.name for path in source_directory.glob("*.json"))
        packaged_files = sorted(path.name for path in packaged_directory.glob("*.json"))
        self.assertEqual(source_files, packaged_files)
        for filename in source_files:
            with self.subTest(filename=filename):
                source = source_directory / filename
                packaged = packaged_directory / filename
                self.assertEqual(source.read_bytes(), packaged.read_bytes())
                self.assertEqual(
                    load_scenario(source).name,
                    load_scenario(packaged).name,
                )

    def test_packaged_schema_matches_repository_schema(self):
        source = ROOT / "schemas" / "scenario.schema.json"
        packaged = ROOT / "cuson" / "data" / "schemas" / "scenario.schema.json"
        self.assertTrue(packaged.is_file())
        self.assertEqual(source.read_bytes(), packaged.read_bytes())

    def test_packaged_scenario_fallback_works_without_checkout(self):
        missing_source_directory = ROOT / "build" / "source-scenarios-not-present"
        with patch("cuson.io._SOURCE_SCENARIOS", missing_source_directory):
            default_path = default_scenario_path()
            self.assertEqual(default_path.parent, _PACKAGED_SCENARIOS)
            self.assertEqual(load_scenario(default_path).name, "Connected city baseline")
            catalog = list_available_scenarios()
            self.assertEqual(len(catalog), 4)


if __name__ == "__main__":
    unittest.main()
