# CUSON: Connected Urban Systems Operating Network

CUSON is a connected-urban-systems simulation and investigation platform. Its original Python CLI remains an offline, dependency-aware simulator for service continuity and resilience studies. CUSON 1.2.0 also adds an optional FastAPI service with named-user authentication, role-based permissions, and PostgreSQL-backed investigation cases.

The C++17 reference application provides the built-in connected-city baseline. The authenticated API stores case records and snapshots of the existing deterministic analyses; it does not connect to live sensors, control systems, or dispatch networks.

## Capabilities

- Model energy, water, transport, telecommunications, healthcare, waste, and public-safety services.
- Define service capacities, demand, display units, baseline availability, priority weights, and upstream dependencies.
- Validate scenario structure, supported fields, identifiers, sectors, numeric boundaries, dependency references, duplicate IDs, and dependency cycles.
- Reject duplicate JSON keys, non-standard numeric constants, invalid UTF-8, control characters in display names, and scenario files larger than 1 MiB.
- Propagate dependency degradation in deterministic topological order.
- Calculate effective availability, available capacity, delivered service, service-level demand coverage, and health status.
- Calculate a city-wide priority-weighted service coverage score without adding quantities that use different physical units.
- Compare baseline conditions with power, water, and telecommunications disruption scenarios.
- Validate scenarios without running a report using `--validate-only`.
- Run one-at-a-time complete service outage sensitivity analysis with `--analyze-outages`, including ranked city-wide coverage loss and downstream impact details.
- Build a dependency-aware repair schedule with `--plan-recovery`, configurable repair times, crew requirements, and a bounded crew pool.
- Export text or JSON reports to files using atomic replacement, with optional UTC run metadata and SHA-256 input hashes.
- List and validate the bundled scenario catalog with `--list-scenarios`.
- Install the original pure-Python CLI as a `cuson` command, or run it in a non-root Docker container.
- Provision named users with Argon2-hashed passwords, short-lived signed access tokens, password change, logout/revocation, and database-backed sign-in throttling.
- Enforce administrator, investigator, analyst, and viewer permissions on API routes and investigator case scope.
- Store PostgreSQL investigation cases, administrator assignments, append-only case notes, scenario input snapshots, generated analysis reports, and audit events.
- Apply version-checked case updates and validated case-status transitions.
- Run the optional FastAPI service with OpenAPI documentation and database readiness checks.
- Run locally with Python's standard library or build the C++17 reference application with CMake.

## Requirements

- Python 3.10 or newer for the scenario-driven application and tests.
- CMake 3.20 or newer and a C++17-compatible compiler for the C++ reference application.
- The CLI requires no Python runtime packages, database, cloud account, or API key.
- The optional API requires the `api` extra and PostgreSQL 17 or newer for the supplied Compose deployment.
- Package builds use the setuptools build backend.

## Quick start

### Python simulator

From the repository root:

```bash
python main.py
```

Run the included disruption scenarios:

```bash
python main.py --scenario scenarios/grid-disruption.json
python main.py --scenario scenarios/water-disruption.json
python main.py --scenario scenarios/telecom-disruption.json
```

Print machine-readable JSON:

```bash
python main.py --format json
python main.py --scenario scenarios/grid-disruption.json --format json
```

Validate the scenario and dependency graph without printing a simulation report:

```bash
python main.py --validate-only
python main.py --scenario scenarios/telecom-disruption.json --validate-only
```

Show command options or the application version:

```bash
python main.py --help
python main.py --version
```

On Windows PowerShell, use `py` instead of `python` when that is how Python is installed:

```powershell
py main.py --format json
py main.py --validate-only
py main.py --analyze-outages --format json
py main.py --scenario scenarios/grid-disruption.json --plan-recovery --crews 2
py main.py --scenario scenarios/grid-disruption.json --plan-recovery --crews 2 --format json
```

### Installable Python command

Create an isolated environment and install the project:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install .
cuson --version
cuson --list-scenarios
cuson
```

On Windows PowerShell:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install .
cuson --version
cuson --list-scenarios
cuson --list-scenarios --format json
```

The package contains the four bundled examples, so the installed command can run outside the repository checkout. The CLI runtime uses only the Python standard library.

Export a report with reproducibility metadata:

```bash
cuson --scenario scenarios/grid-disruption.json --plan-recovery --crews 2 --format json --include-metadata --output reports/recovery.json
```

The destination directory must already exist. File output uses a temporary file plus atomic replacement, and the CLI refuses to overwrite a scenario input. Run `cuson --help` for the full option list.

### Scenario catalog

List and validate the bundled examples:

```bash
cuson --list-scenarios
cuson --list-scenarios --format json
```

### C++ reference simulator

Configure and build:

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --config Release
cmake --install build --prefix ./install
```

Run the reference simulation:

```bash
./build/cuson
./build/cuson --json
./install/bin/cuson --version
```

On Windows, the build executable is normally `build/Release/cuson.exe` for multi-configuration generators or `build/cuson.exe` for single-configuration generators. The installed executable is under `install/bin/cuson.exe`.

The C++ executable demonstrates the built-in baseline dependency model. Scenario-file parsing, validation, and custom scenario authoring are currently provided by the Python application. Both implementations use the same baseline service data, unit labels, and weighted-coverage formula.

## Scenario format

A scenario is a UTF-8 JSON object with a name and a non-empty `services` array. Each service requires a unique ID, display name, supported sector, positive capacity, and non-negative demand. Availability, unit, priority weight, and dependencies are optional.

```json
{
  "name": "Water and power stress test",
  "services": [
    {
      "id": "power_grid",
      "name": "Electric power grid",
      "sector": "energy",
      "unit": "MW",
      "capacity": 1000,
      "demand": 800,
      "availability": 0.55,
      "priority_weight": 1.5
    },
    {
      "id": "water_utility",
      "name": "Water utility",
      "sector": "water",
      "unit": "ML/day",
      "capacity": 700,
      "demand": 600,
      "availability": 0.98,
      "priority_weight": 2.0,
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

The `unit` property is a display label, such as `MW`, `ML/day`, `beds`, or `tonnes/day`. Capacity, demand, and delivered values for one service must use the same unit. CUSON does not convert units or check dimensional consistency, so scenario authors must supply compatible values.

The complete machine-readable schema is [schemas/scenario.schema.json](schemas/scenario.schema.json). The application enforces additional relational checks that JSON Schema alone cannot express, including unique service IDs, valid dependency references, no repeated dependencies, and an acyclic dependency graph.

Supported sectors are `energy`, `water`, `transport`, `telecommunications`, `healthcare`, `waste`, and `public_safety`. Service IDs must start with a lowercase letter and contain only lowercase letters, digits, underscores, or hyphens. IDs are limited to 32 characters. Service names are limited to 100 characters, unit labels to 24 characters, and scenario names to 120 characters. A scenario can contain at most 250 services and the JSON file cannot exceed 1 MiB.

Each dependency's `service_id` must refer to a different service in the same scenario. `minimum_availability` must be between 0.01 and 1.0. `priority_weight` must be between 0.01 and 100.0. Optional `repair_duration_hours` must be between 0.01 and 720.0. A repair task is created only for a service with this field when its independent availability is below 100%. Optional `repair_crews_required` must be an integer from 1 to 20, defaults to 1 for a configured repair, and is valid only when `repair_duration_hours` is supplied. These repair fields describe the assumed time and abstract crew count needed to restore the service's independent availability to 100%. Unknown fields are rejected so a misspelled configuration value cannot silently go unused.

## Included scenarios

| Scenario file | Primary disruption | Main downstream effects |
|---|---|---|
| `default.json` | Baseline operating conditions | Reference state |
| `grid-disruption.json` | Electric power availability falls | Water, telecom, healthcare, transport, waste, and emergency response |
| `water-disruption.json` | Water availability falls | Healthcare and waste services |
| `telecom-disruption.json` | Telecom availability falls | Healthcare, public transport, and emergency response |

These are illustrative scenarios, not forecasts or descriptions of actual city conditions. Their numeric values are synthetic inputs chosen to demonstrate the dependency model.

## Single-service outage analysis

Run a one-at-a-time complete outage analysis for every service in a scenario:

```bash
python main.py --analyze-outages
python main.py --analyze-outages --format json
python main.py --scenario scenarios/water-disruption.json --analyze-outages --format json
```

CUSON first calculates the scenario baseline. It then sets one service's independent availability to zero, recalculates the full dependency graph, and repeats this process for every service. Results are ranked by the reduction in city-wide priority-weighted coverage, with downstream affected-service count and service ID as deterministic tie-breakers.

The JSON report includes the baseline score, the coverage score after each hypothetical outage, coverage loss in percentage points, and downstream services whose effective availability or individual coverage changes. The outage service itself is shown as the intervention being tested, not as a downstream affected service.

This is a deterministic sensitivity analysis. It does not estimate outage probabilities, duration, restoration time, simultaneous failures, financial loss, human impact, or real-world risk. The ranking depends on scenario inputs and priority weights. It should not be interpreted as a prediction or as a substitute for engineering or emergency-management assessment.

## Recovery planning

Create a crew-constrained restoration schedule for a disrupted scenario:

```bash
python main.py --scenario scenarios/grid-disruption.json --plan-recovery --crews 2
python main.py --scenario scenarios/grid-disruption.json --plan-recovery --crews 2 --format json
python main.py --scenario scenarios/water-disruption.json --plan-recovery --crews 3
```

A service becomes a repair task only when `repair_duration_hours` is explicitly supplied and its independent availability is below 100%. The duration is the assumed time to restore that service's independent availability to 100%; `repair_crews_required` is the number of abstract crews that must work on the repair at the same time and defaults to 1. The planner accepts 1 to 20 available crews and rejects a plan when a damaged service requires more crews than the available pool.

Repairs are dependency-aware: a task cannot begin until every direct dependency's effective availability meets that dependency's configured `minimum_availability` threshold, including any upstream cascade. A prerequisite does not need to reach 100% when the scenario requires less. A service with degraded independent availability but no configured repair duration is not scheduled; when its effective availability blocks a dependent repair, the planner returns an error that identifies the remaining work. The planner fills available crew slots using a deterministic greedy ranking based on the modeled increase in city-wide weighted coverage per crew-hour. It then advances the timeline to the next task completion and reevaluates which repairs are ready.

The report contains start and end hours, assigned crew numbers, prerequisite service IDs, estimated marginal coverage gain, total schedule duration, and modeled city coverage before and after restoration. Tasks that start at the same time can have overlapping and interacting effects, so per-task coverage gains are marginal estimates at their start state and must not be summed.

This method is a scheduling heuristic, not a proven optimal resource-constrained schedule. It assumes each repair runs for its full configured duration without interruption, crews remain available for the entire task, and each repaired service returns to 100% independent availability. It does not model travel time, shifts, fatigue, spare parts, geographic distance, repair uncertainty, or partial repairs. Example repair durations and crew requirements are synthetic assumptions.

## Scenario comparison

Compare a reference scenario with a proposed intervention, alternative design, or disruption scenario:

```bash
python main.py --scenario scenarios/default.json --compare-with scenarios/grid-disruption.json
python main.py --scenario scenarios/default.json --compare-with scenarios/grid-disruption.json --format json
cuson --scenario scenarios/default.json --compare-with scenarios/grid-disruption.json --format json --include-metadata
```

The `--scenario` file is the baseline and `--compare-with` is the candidate. The report compares city-wide priority-weighted coverage and mean effective availability, then identifies service-level improvements, regressions, availability-only changes, additions, and removals. Shared services are matched by service ID.

Service coverage and effective availability are dimensionless ratios, so their changes can be compared without adding unlike physical quantities. Capacity and demand values are not subtracted or converted. The report retains both unit labels when a service's unit changes. A city-wide score can also change when service membership or priority weights change; inspect the portfolio counts and per-service results before attributing a difference to an intervention. Positive percentage-point changes indicate improvement. This deterministic comparison is not a forecast.

## Simulation model

CUSON evaluates upstream services before downstream services. Independent service availability is the configured `availability` fraction. For each dependency, the upstream effective availability is compared with the configured minimum:

`dependency multiplier = min(1, upstream availability / minimum availability)`

The downstream effective availability is its own availability multiplied by all dependency multipliers. Available capacity is capacity multiplied by effective availability. Delivered service is the smaller of demand and available capacity.

For each service, demand coverage is:

`service coverage = delivered service / service demand`

A zero-demand service is treated as fully covered. The city-wide `demand_coverage` report field is the priority-weighted average of the individual service coverage ratios:

`city coverage = sum(service coverage * priority weight) / sum(priority weights)`

This avoids adding electricity, water, passenger trips, and other quantities that have different physical units. The default priority weight is 1.0 for every service, giving each service equal influence. Scenario authors can set a higher weight for services that should have greater influence on the planning score. Weights are explicit modeling assumptions and should be justified for each study.

The report also includes the unweighted mean effective availability. It is a separate reliability indicator and is not the same as service coverage.

Status thresholds use the city-wide weighted coverage score:

| Status | Weighted service coverage |
| --- | ---: |
| Healthy | 90% or higher |
| Degraded | 60% to below 90% |
| Critical | Below 60% |

These formulas are transparent planning assumptions, not calibrated engineering models. Adjust scenario values, units, priorities, and thresholds to match the intended study. Results depend entirely on the supplied scenario data.

## Report fields

The Python JSON report includes the scenario name, service count, mean effective availability, weighted city-wide demand coverage, the coverage method identifier, overall status, and ordered per-service results. Each service result includes its base and effective availability, available capacity, demand, delivered amount, unit label, individual coverage, priority weight, status, and the multiplier from each dependency.

The command exits with code `0` on success and code `2` for invalid input or scenario loading errors. Error messages are written to standard error; a failed run does not emit a partial report.

## Authenticated API and investigation cases

The API is an optional installation profile; it does not add dependencies to the offline CLI:

```bash
python -m pip install ".[api]"
```

The supplied Docker Compose stack starts PostgreSQL and the FastAPI service. Copy `.env.example` to `.env`, replace the database password and JWT signing key with cryptographically random values, and follow [the API deployment guide](docs/DEPLOYMENT.md#postgresql-and-authenticated-api). Migrations and initial administrator provisioning are explicit one-time commands; there is no default production account.

The API exposes interactive documentation at `/api/docs`, OpenAPI at `/api/openapi.json`, and readiness/liveness checks. See [the API reference](docs/API.md) for authentication, roles, endpoints, case workflows, and stored analyses.

## Project structure

```text
.
├── .github/workflows/ci.yml      # Python, C++, package, and Docker checks
├── cuson/
│   ├── api/                      # FastAPI auth, RBAC, and case-management service
│   ├── cli.py                    # command-line application
│   ├── comparison.py             # baseline-to-candidate scenario comparison
│   ├── engine.py                 # simulation, outage, and recovery engines
│   ├── io.py                     # validation, catalog, reports, metadata, and export
│   ├── models.py                 # immutable domain models and validation
│   └── data/                     # packaged scenarios and JSON Schema
├── docs/
│   ├── API.md                    # named-user, roles, cases, and analysis API
│   ├── ARCHITECTURE.md           # module boundaries and runtime flow
│   ├── DEPLOYMENT.md             # installation, wheel, and Docker deployment
│   └── SECURITY.md               # security scope and safe operating boundary
├── scenarios/                    # editable source scenario examples
├── schemas/                      # scenario authoring schema
├── tests/                        # unit, CLI, and package-data tests
├── Dockerfile                    # non-root CLI container
├── Dockerfile.api                 # non-root authenticated API container
├── docker-compose.yml             # PostgreSQL and API services
├── alembic.ini                    # migration configuration
├── migrations/                    # versioned PostgreSQL schema migrations
├── pyproject.toml                # Python package and console entry point
├── CMakeLists.txt                # C++17 build and CTest definitions
├── main.cpp                      # C++ reference simulator
└── main.py                       # source-checkout Python entry point
```

## Development and testing

The offline CLI and simulation engine use the Python standard library. To run the full test suite, including authenticated API integration tests, install the optional API and test dependencies and configure a **disposable PostgreSQL test database**. The API test suite clears its own test tables between tests; never point it at a production database.

```bash
python -m pip install ".[api,test]"
export CUSON_DATABASE_URL="postgresql+psycopg://USER:PASSWORD@HOST:5432/cuson_test"
export CUSON_JWT_SECRET="$(python -c 'import secrets; print(secrets.token_hex(32))')"
alembic upgrade head
python -m unittest discover -s tests -v
```

For the offline CLI only, install the core package and run it without PostgreSQL:

```bash
python -m pip install .
cuson --version
cuson --list-scenarios
cuson
```

Build and test the C++ executable:

```bash
cmake -S . -B build
cmake --build build --parallel
ctest --test-dir build --output-on-failure
```

GitHub Actions tests Python 3.10, 3.11, 3.12, and 3.13 against PostgreSQL, runs Alembic migrations and API integration tests, builds the C++ application, runs CTest, compares Python/C++ baseline metrics, verifies the installable Python package and both Docker images, and runs the authenticated API container.

## Configuration

The offline CLI requires no environment variables. The optional API requires `CUSON_DATABASE_URL` and `CUSON_JWT_SECRET`; the Docker Compose deployment reads these from `.env`. Select a scenario with `--scenario PATH`, select output with `--format text` or `--format json`, and use one of `--validate-only`, `--analyze-outages`, `--plan-recovery`, `--compare-with CANDIDATE`, or `--list-scenarios`. Analysis modes cannot be combined. `--output PATH` writes a report or catalog to a file, and `--include-metadata` adds UTC run details and SHA-256 hashes to simulation/analysis reports. In comparison mode, `--scenario` is the baseline and `--compare-with` is the candidate. The `--crews` option is only valid with `--plan-recovery`.

`requirements.txt` stays package-free for the offline CLI. Optional API dependencies and HTTP test dependencies are declared as the `api` and `test` extras in `pyproject.toml`.

## Deployment

CUSON can be installed as a Python CLI or run from a non-root CLI container. The optional authenticated API is deployed separately with PostgreSQL using Docker Compose. See [the deployment guide](docs/DEPLOYMENT.md), [API reference](docs/API.md), [architecture guide](docs/ARCHITECTURE.md), and [security notes](docs/SECURITY.md). The API manages investigation records and saved analysis snapshots; it is not a live city control plane.

Do not connect the simulator directly to operational controls or use its output as the sole basis for real-world emergency, health, transport, utility, or public-safety decisions. Validate assumptions, unit consistency, priority weights, and data quality with qualified domain owners before using results in planning.

## Troubleshooting

- **`python` is not found:** use `py` on Windows or install Python 3.10+ and ensure it is on `PATH`.
- **Scenario file cannot be read:** check the path, permissions, and UTF-8 encoding. Relative paths are resolved from the current working directory.
- **Invalid JSON:** validate commas, quotes, braces, and numeric values. The error includes the line and column where parsing failed.
- **Duplicate JSON key:** remove the repeated property; duplicate keys are rejected instead of silently choosing one value.
- **Scenario size limit:** keep the UTF-8 JSON file at or below 1 MiB and use no more than 250 services.
- **Unknown field:** check spelling against [the scenario schema](schemas/scenario.schema.json). Unknown properties are rejected.
- **Unknown dependency:** ensure every dependency `service_id` exactly matches a service `id` in the same scenario.
- **Dependency cycle:** remove at least one edge so every service can be evaluated after its dependencies.
- **CMake cannot find a compiler:** install a C++17 compiler and verify that CMake can locate it.
- **CTest cannot find the executable:** build the project before running CTest and use the same build directory for both commands.

## Project status

See [PLAN.md](PLAN.md) for the definition of done, [PROGRESS.md](PROGRESS.md) for current work and blockers, and [CHANGELOG.md](CHANGELOG.md) for version history.
