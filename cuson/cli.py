"""Command-line interface for CUSON."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .engine import simulate
from .io import load_scenario, render_json, render_text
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
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help="validate the scenario and dependency graph without producing a simulation report",
    )
    parser.add_argument("--version", action="version", version="CUSON 1.0.0")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        scenario = load_scenario(args.scenario)
        report = simulate(scenario)
    except ScenarioError as exc:
        print(f"CUSON error: {exc}", file=sys.stderr)
        return 2
    except (OSError, ValueError, TypeError, OverflowError, RecursionError) as exc:
        print(f"CUSON error: {exc}", file=sys.stderr)
        return 2

    if args.validate_only:
        print(f"Scenario valid: {scenario.name} ({report.service_count} services).")
        return 0

    output = render_json(report) if args.format == "json" else render_text(report)
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
