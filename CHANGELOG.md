# Changelog

All notable changes to CUSON are recorded here.

## Unreleased

### Added

- Added optional FastAPI service with named-user authentication, Argon2 password hashing, short-lived JWT access tokens, logout/password-change revocation, and PostgreSQL-backed login throttling.
- Added administrator-managed users and roles (admin, investigator, analyst, viewer), case-level access scope, investigator assignment, optimistic case version checks, and validated status transitions.
- Added PostgreSQL-backed investigation cases, append-only note and analysis records, scenario input snapshots, stored simulation/outage/recovery/comparison reports, and audit history.
- Added Alembic schema migrations, one-time first-administrator bootstrap, PostgreSQL/API Docker Compose deployment, non-root API image, readiness/liveness endpoints, and API documentation.
- Added PostgreSQL integration tests for authentication, lockout/throttling, role permissions, user lifecycle, case workflows, analysis storage, and audit access.


### Added

- Added an installable `cuson` console command and packaged copies of the scenario examples and JSON Schema.
- Added `--list-scenarios`, atomic report-file output with `--output`, and opt-in run metadata with scenario SHA-256 hashes.
- Added a non-root Docker image, deployment instructions, architecture documentation, and security boundary notes.
- Added CI smoke checks for installed-package use, packaged scenario data, report export, and Docker execution.
- Expanded the compatibility matrix to Python 3.10, 3.11, 3.12, and 3.13; aligned the Python and C++ CLI version identifiers at 1.1.0.
- Added deterministic baseline-to-candidate scenario comparison with city-wide coverage deltas, service-level change classifications, and added/removed service reporting.
- Added one-at-a-time complete service outage sensitivity analysis with city-wide coverage loss and downstream impact rankings.
- Added deterministic dependency-aware recovery scheduling with crew limits, repair durations, prerequisite checks, and modeled coverage-gain ranking.
- Added repair metadata validation, recovery-plan JSON/text reports, CLI options, and CI schedule-integrity checks. A repair task is created only when repair duration is explicitly configured.
- Added JSON and text output for outage analysis through the `--analyze-outages` command-line option.
- Added regression tests for cascading outages, deterministic ranking, zero incremental impact from an already unavailable service, and input immutability.


### Improved

- Improved report reproducibility and operational portability without adding Python runtime dependencies.
- Replaced cross-sector raw-demand aggregation with priority-weighted averaging of service-level coverage, avoiding invalid addition of unlike physical units.
- Added configurable per-service priority weights and explicit unit labels for capacity, demand, and delivered values.
- Added strict JSON parsing, duplicate-key rejection, a 1 MiB input limit, UTF-8 validation, and display-name control-character checks.
- Added `--validate-only` for checking scenario and dependency graph validity without printing a simulation report.
- Added a JSON Schema for scenario authoring.
- Added water-shortage and telecommunications-outage scenarios to demonstrate additional dependency cascades.
- Expanded validation and simulation tests and added Python/C++ baseline metric and unit parity to CI.
- Expanded CI coverage to supported Python 3.10, 3.12, and 3.13 runtimes.
- Pinned GitHub Actions to immutable commit SHAs, disabled persisted checkout credentials, and added workflow concurrency and timeout controls.

## 1.0.0 - 2026-12-23

### Added

- Dependency-aware urban infrastructure simulation with deterministic topological evaluation.
- Scenario validation for service identifiers, sectors, capacities, demand, availability, dependency references, and dependency cycles.
- Python command-line interface with text and JSON reports.
- Connected-city baseline and regional power-disruption scenario examples.
- C++17 reference simulation and CMake build/test support.
- Python unit and CLI integration tests, CTest smoke tests, and GitHub Actions CI.
- Project plan, operating documentation, and progress tracking.

### Changed

- Replaced the initialization-only Python and C++ programs with working simulation entry points.
- Expanded repository ignore rules for Python, CMake, local environments, and generated files.
