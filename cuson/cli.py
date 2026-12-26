"""Command-line interface for CUSON."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__

from .comparison import compare_scenarios
from .engine import analyze_single_service_outages, plan_recovery, simulate
from .io import (
    build_run_metadata,
    default_scenario_path,
    list_available_scenarios,
    load_scenario,
    render_json,
    render_metadata_text,
    render_outage_analysis_text,
    render_recovery_plan_text,
    render_scenario_comparison_text,
    render_text,
    write_text_atomically,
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
        default=None,
        help="path to a CUSON scenario JSON file (default: bundled baseline scenario)",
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
    analysis.add_argument(
        "--list-scenarios",
        action="store_true",
        help="list and validate the scenario examples bundled with CUSON",
    )
    parser.add_argument(
        "--crews",
        type=int,
        default=None,
        help="number of repair crews available to --plan-recovery (default: 2; range: 1-20)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        metavar="PATH",
        help="write the report atomically to a UTF-8 file instead of standard output",
    )
    parser.add_argument(
        "--include-metadata",
        action="store_true",
        help="include UTC run details and SHA-256 hashes of scenario inputs",
    )
    parser.add_argument("--version", action="version", version=f"CUSON {__version__}")
    return parser


def _render_scenario_catalog(output_format: str) -> str:
    scenarios = list_available_scenarios()
    if output_format == "json":
        return render_json({
            "scenario_count": len(scenarios),
            "scenarios": scenarios,
        })
    lines = ["Bundled CUSON scenarios:"]
    for item in scenarios:
        lines.append(
            f"- {item['filename']}: {item['name']} ({item['service_count']} services)"
        )
    return "\n".join(lines)


def _resolve_path(path: Path) -> Path:
    return path.expanduser().resolve()


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    if args.crews is not None and not args.plan_recovery:
        parser.error("--crews requires --plan-recovery")
    if args.include_metadata and (args.validate_only or args.list_scenarios):
        parser.error("--include-metadata applies to simulation and analysis reports only")

    try:
        if args.list_scenarios:
            output = _render_scenario_catalog(args.format)
            if args.output is not None:
                output_path = _resolve_path(args.output)
                protected_scenarios = [
                    path.resolve()
                    for path in default_scenario_path().parent.glob("*.json")
                ]
                if output_path in protected_scenarios:
                    raise ScenarioError("report output path must not overwrite a bundled scenario")
                write_text_atomically(output_path, output)
                print(f"Wrote scenario catalog to {args.output}")
            else:
                print(output)
            return 0

        scenario_path = args.scenario or default_scenario_path()
        scenario = load_scenario(scenario_path)

        if args.validate_only:
            report = simulate(scenario)
            output = f"Scenario valid: {scenario.name} ({report.service_count} services)."
        elif args.analyze_outages:
            report = analyze_single_service_outages(scenario)
            output = (
                render_json(report)
                if args.format == "json"
                else render_outage_analysis_text(report)
            )
        elif args.plan_recovery:
            report = plan_recovery(scenario, crews=2 if args.crews is None else args.crews)
            output = (
                render_json(report)
                if args.format == "json"
                else render_recovery_plan_text(report)
            )
        elif args.compare_with is not None:
            candidate_path = args.compare_with.expanduser()
            candidate = load_scenario(candidate_path)
            report = compare_scenarios(scenario, candidate)
            output = (
                render_json(report)
                if args.format == "json"
                else render_scenario_comparison_text(report)
            )
        else:
            report = simulate(scenario)
            output = render_json(report) if args.format == "json" else render_text(report)

        if args.include_metadata:
            input_paths = [("baseline", scenario_path)]
            mode = "simulation"
            if args.compare_with is not None:
                input_paths.append(("candidate", args.compare_with.expanduser()))
                mode = "scenario_comparison"
            elif args.analyze_outages:
                mode = "outage_analysis"
            elif args.plan_recovery:
                mode = "recovery_planning"
            metadata = build_run_metadata(input_paths, mode=mode)
            if args.format == "json":
                payload = report.to_dict()
                payload["run_metadata"] = metadata
                output = render_json(payload)
            else:
                output = f"{render_metadata_text(metadata)}\n\n{output}"

        if args.output is not None:
            output_path = _resolve_path(args.output)
            protected_inputs = [scenario_path.expanduser().resolve()]
            if args.compare_with is not None:
                protected_inputs.append(args.compare_with.expanduser().resolve())
            if output_path in protected_inputs:
                raise ScenarioError("report output path must not overwrite a scenario input file")
            write_text_atomically(output_path, output)
            print(f"Wrote report to {output_path}")
        else:
            print(output)
    except ScenarioError as exc:
        print(f"CUSON error: {exc}", file=sys.stderr)
        return 2
    except (OSError, ValueError, TypeError, OverflowError, RecursionError) as exc:
        print(f"CUSON error: {exc}", file=sys.stderr)
        return 2

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
