"""Command-line interface for CUSON."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .engine import analyze_single_service_outages, simulate
from .io import load_scenario, render_json, render_outage_analysis_text, render_text
from .models import ScenarioError


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cuson",
        description="Simulate connected urban infrastructure dependencies and service continuity.",
    )
    parser.add_argument(
        "--scenario",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "scenarios" / "default.json",
        help="path to a CUSON scenario JSON file (default: scenarios/default.json)",
    )
    parser.add_argument("--format", choices=("text", "json"), default="text", help="report format")
    analysis = parser.add_mutually_exclusive_group()
    analysis.add_argument(
        "--validate-only",
        action="store_true",
        help="validate the scenario and dependency graph without producing a simulation report",
    )
    analysis.add_argument(
        "--analyze-outages",
        action="store_true",
        help="rank one-at-a-time service outages by total city-wide coverage loss and downstream impact",
    )
    parser.add_argument("--version", action="version", version="CUSON 1.0.0")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        scenario = load_scenario(args.scenario)
        if args.validate_only:
            report = simulate(scenario)
            print(f"Scenario valid: {scenario.name} ({report.service_count} services).")
            return 0
        if args.analyze_outages:
            report = analyze_single_service_outages(scenario)
            output = render_json(report) if args.format == "json" else render_outage_analysis_text(report)
        else:
            report = simulate(scenario)
            output = render_json(report) if args.format == "json" else render_text(report)
    except ScenarioError as exc:
        print(f"CUSON error: {exc}", file=sys.stderr)
        return 2
    except (OSError, ValueError, TypeError, OverflowError, RecursionError) as exc:
        print(f"CUSON error: {exc}", file=sys.stderr)
        return 2

    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
