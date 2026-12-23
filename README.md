# CUSON: Connected Urban Systems Operating Network

CUSON is a local, dependency-aware simulation of connected urban infrastructure. It models essential city services, the services they depend on, available capacity, demand coverage, and cascading effects when an upstream service is degraded.

The Python implementation accepts scenario JSON files and produces text or machine-readable JSON reports. A C++17 reference application provides a dependency-free built-in city simulation. Neither implementation connects to live sensors, control systems, or dispatch networks.

## Capabilities

- Model energy, water, transport, telecommunications, healthcare, waste, and public-safety services.
- Define service capacities, demand, baseline availability, and upstream dependencies.
- Validate scenario data, dependency references, duplicate IDs, numeric boundaries, and circular dependencies.
- Propagate dependency degradation in deterministic topological order.
- Calculate effective availability, available capacity, delivered service, demand coverage, and service status.
- Compare a connected-city baseline with a regional power disruption scenario.
- Export a stable JSON report for further analysis or integration.
- Run locally with Python's standard library or build the C++17 reference application with CMake.

## Requirements

- Python 3.10 or newer for the scenario-driven application and tests.
- CMake 3.20 or newer and a C++17-compatible compiler for the C++ reference application.
- No Python runtime packages, API keys, database, cloud account, or paid service is required.

## Quick start

### Python simulator

From the repository root:

```bash
python main.py
```

Run a supplied disruption scenario:

```bash
python main.py --scenario scenarios/grid-disruption.json
```

Print machine-readable JSON:

```bash
python main.py --format json
python main.py --scenario scenarios/grid-disruption.json --format json
```

Show command options or the application version:

```bash
python main.py --help
python main.py --version
```

On Windows PowerShell, use `py` instead of `python` when that is how Python is installed:

```powershell
py main.py --format json
```

### C++ reference simulator

Configure and build:

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --config Release
```

Run the reference simulation:

```bash
./build/cuson
./build/cuson --json
```

On Windows, the executable is normally `build/Release/cuson.exe` for multi-configuration generators or `build/cuson.exe` for single-configuration generators.

The C++ executable demonstrates the built-in baseline dependency model. Scenario-file parsing and custom scenario authoring are currently provided by the Python application.

## Scenario format

A scenario is a UTF-8 JSON object with a name and a non-empty `services` array. Each service has a unique ID, display name, supported sector, positive capacity, non-negative demand, optional availability, and optional dependencies.

```json
{
  "name": "Water and power stress test",
  "services": [
    {
      "id": "power_grid",
      "name": "Electric power grid",
      "sector": "energy",
      "capacity": 1000,
      "demand": 800,
      "availability": 0.55
    },
    {
      "id": "water_utility",
      "name": "Water utility",
      "sector": "water",
      "capacity": 700,
      "demand": 600,
      "availability": 0.98,
      "dependencies": [
        {
          "service_id": "power_grid",
          "minimum_availability": 0.8
        }
      ]
    }
  ]
}
```

Supported sectors are `energy`, `water`, `transport`, `telecommunications`, `healthcare`, `waste`, and `public_safety`. Service IDs must start with a lowercase letter and contain only lowercase letters, digits, underscores, or hyphens. IDs are limited to 32 characters. Service names are limited to 100 characters; scenario names are limited to 120 characters. A scenario can contain at most 250 services.

Each dependency's `service_id` must refer to a different service in the same scenario. `minimum_availability` must be greater than 0 and at most 1. Cycles are rejected because a dependency graph must have a valid evaluation order.

## Simulation model

CUSON evaluates upstream services before downstream services. Independent service availability is the configured `availability` fraction. For each dependency, the upstream effective availability is compared with the configured minimum:

`dependency multiplier = min(1, upstream availability / minimum availability)`

The downstream effective availability is its own availability multiplied by all dependency multipliers. Available capacity is capacity multiplied by effective availability. Delivered service is the smaller of demand and available capacity.

Demand coverage is delivered service divided by demand. A zero-demand service is treated as fully covered. Aggregate demand coverage is total delivered service divided by total demand.

Status thresholds:

| Status | Demand coverage |
| --- | ---: |
| Healthy | 90% or higher |
| Degraded | 60% to below 90% |
| Critical | Below 60% |

These formulas are transparent planning assumptions, not calibrated engineering models. Adjust scenario values and thresholds to match the intended study. Results depend entirely on the supplied scenario data.

## Report fields

The Python JSON report includes the scenario name, service count, average effective availability, aggregate demand coverage, overall status, and ordered per-service results. Each service result includes its base and effective availability, available capacity, demand, delivered amount, coverage, status, and the multiplier from each dependency.

The command exits with code `0` on success and code `2` for invalid input or scenario loading errors. Error messages are written to standard error; a failed run does not emit a partial report.

## Project structure

```text
.
├── .github/workflows/ci.yml     # automated Python and C++ checks
├── cuson/
│   ├── cli.py                   # Python command-line interface
│   ├── engine.py                # graph evaluation and report calculations
│   ├── io.py                    # JSON input and report formatting
│   └── models.py                # domain types and validation
├── scenarios/
│   ├── default.json             # connected-city baseline
│   └── grid-disruption.json     # power disruption scenario
├── tests/
│   ├── test_cli.py              # command-line integration tests
│   └── test_engine.py           # validation and simulation unit tests
├── CMakeLists.txt               # C++17 build and CTest definitions
├── main.cpp                     # C++ reference simulator
├── main.py                      # Python entry point
├── PLAN.md                      # definition of done and milestones
└── PROGRESS.md                  # implementation and verification log
```

## Development and testing

CUSON has no third-party Python dependencies. Install a Python 3.10+ interpreter, then run:

```bash
python -m unittest discover -s tests -v
```

Build and test the C++ executable:

```bash
cmake -S . -B build
cmake --build build --parallel
ctest --test-dir build --output-on-failure
```

GitHub Actions runs the Python test suite, configures and builds the C++ application, and executes CTest for pushes and pull requests targeting `main`.

## Configuration

No environment variables are required. `.env.example` documents that the application is offline-first and needs no API keys. Select a scenario with `--scenario PATH` and select output with `--format text` or `--format json`.

`requirements.txt` is intentionally package-free because all runtime and test functionality uses the Python standard library.

## Deployment

CUSON is a command-line planning and analysis tool. It is designed to run on a workstation, in a controlled batch job, or inside a CI runner. No web server or infrastructure deployment is included because the repository has no live data ingestion, control-plane, or hosted-service requirement. For repeatable use, version the scenario JSON alongside the analysis and retain the generated JSON report with the study record.

Do not connect the simulator directly to operational controls or use its output as the sole basis for real-world emergency, health, transport, utility, or public-safety decisions. Validate assumptions and data quality with qualified domain owners before using results in planning.

## Troubleshooting

- **`python` is not found:** use `py` on Windows or install Python 3.10+ and ensure it is on `PATH`.
- **Scenario file cannot be read:** check the path, permissions, and UTF-8 encoding. Relative paths are resolved from the current working directory.
- **Invalid JSON:** validate commas, quotes, braces, and numeric values. The error includes the line and column where parsing failed.
- **Unknown dependency:** ensure every dependency `service_id` exactly matches a service `id` in the same scenario.
- **Dependency cycle:** remove at least one edge so every service can be evaluated after its dependencies.
- **CMake cannot find a compiler:** install a C++17 compiler and verify that CMake can locate it.
- **CTest cannot find the executable:** build the project before running CTest and use the same build directory for both commands.

## Project status

See [PLAN.md](PLAN.md) for the definition of done, [PROGRESS.md](PROGRESS.md) for current work and blockers, and [CHANGELOG.md](CHANGELOG.md) for version history.
