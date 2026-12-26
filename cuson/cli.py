"""Command-line interface for CUSON."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .comparison import compare_scenarios
from .engine import analyze_single_service_outages, plan_recovery, simulate
from .io import (
    load_scenario,
    render_json,
    render_outage_analysis_text,
    render_recovery_plan_text,
    render_scenario_comparison_text,
    render_text,
)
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
    analysis.add_argument(
        "--plan-recovery",
        action="store_true",
        help="schedule damaged-service restoration with dependency and repair-crew constraints",
    )
    analysis.add_argument(
        "--compare-with",
        type=Path,
        metavar="CANDIDATE",
        help="compare the --scenario baseline against a candidate scenario JSON file",
    )
    parser.add_argument(
        "--crews",
        type=int,
        default=None,
        help="number of repair crews available to --plan-recovery (default: 2; range: 1-20)",
    )
    parser.add_argument("--version", action="version", version="CUSON 1.0.0")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    if args.crews is not None and not args.plan_recovery:
        parser.error("--crews requires --plan-recovery")
    try:
        scenario = load_scenario(args.scenario)
        if args.validate_only:
            report = simulate(scenario)
            print(f"Scenario valid: {scenario.name} ({report.service_count} services).")
            return 0
        if args.analyze_outages:
            report = analyze_single_service_outages(scenario)
            output = render_json(report) if args.format == "json" else render_outage_analysis_text(report)
        elif args.plan_recovery:
            report = plan_recovery(scenario, crews=2 if args.crews is None else args.crews)
            output = render_json(report) if args.format == "json" else render_recovery_plan_text(report)
        elif args.compare_with is not None:
            candidate = load_scenario(args.compare_with)
            report = compare_scenarios(scenario, candidate)
            output = (
                render_json(report)
                if args.format == "json"
                else render_scenario_comparison_text(report)
            )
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
