# CUSON progress

## Current state

- Main branch contains the single-service outage sensitivity feature and the dependency-aware recovery planner, with regression tests, documentation, and CI smoke checks.
- Development branch `feat/scenario-comparison-analysis` adds scenario comparison, packages CUSON 1.2.0 as an installable CLI, and adds the optional authenticated PostgreSQL investigation API; pull request #1 is open for review.
- Recovery planner feature commit: `4d3fedf47e0ed257f2dc81c169a15305dadcf6a1`.
- Recovery metadata and dependency-readiness correction: `c22f778ce8b118fa65276dc77b2243ead38fe9a8`.
- Dependency-threshold correction: `c533f149f516fbb0e4080273240aa059ec1070d1`.
- Feature implementation commit: `56b93bd78a3dc69a3b24d4f5e09c7a4c70690c2a`.
- Regression test commit: `83d4c1e394e17515d9feaf67db2fd25aac1a0601`.
- Documentation commit: `53820d1cc9d733030462191888d26f65581329de`.
- CI validation commit: `dbf6b0e4a31ee48b11d5009bb600ac7f69740149`.
- Cleanup commit: `26b2eb6eddb2daf8cfd1cb1ef0a1fc4bff8166d2`.
- The original repository state remains preserved by branch `backup-before-agent`, which points to original commit `5aa51533f91df382203f5ae2cfe5b9460a2455d7`.

## Completed

- [x] Added a FastAPI API package with Argon2 password hashing, signed short-lived JWT access tokens, logout/password-change revocation, and PostgreSQL-backed sign-in throttling.
- [x] Added named-user provisioning, account activation/deactivation, role changes, admin password reset, and protection against disabling/demoting the last active administrator.
- [x] Added server-side role permissions for admin, investigator, analyst, and viewer; investigators are scoped to cases they created or were assigned.
- [x] Added PostgreSQL investigation cases, case assignments, optimistic version updates, status transitions, append-only notes/analyses, persisted scenario snapshots/results, and audit history.
- [x] Added Alembic migration, explicit one-time first-admin bootstrap, API liveness/readiness routes, non-root API image, and PostgreSQL/API Compose stack.
- [x] Final hosted CI workflow `51930450408` passed on 26 December 2026: PostgreSQL migrations and Alembic schema check; RBAC/API integration suite; CLI and C++ checks; fresh API image database migration, one-time admin bootstrap, and HTTP token login.

- [x] Added `--compare-with` for deterministic baseline-to-candidate scenario analysis. Reports city-wide weighted coverage and mean availability deltas, dimensionless service-level changes, status transitions, and service additions/removals.
- [x] Added eight scenario comparison unit and CLI integration tests, including same-scenario zero deltas, unit-label changes, service portfolio changes, deterministic reports, input immutability, and invalid candidate handling.
- [x] Added `pyproject.toml` and the `cuson` console entry point; included the bundled four-scenario catalog and JSON schema in built distributions.
- [x] Added `--list-scenarios` in text/JSON, safe atomic `--output` export, and optional UTC/runtime/input SHA-256 metadata.
- [x] Added a non-root Docker image, Windows/Linux/macOS installation and deployment guide, architecture/security documentation, and CMake installation for the C++ reference executable.
- [x] Expanded CI to Python 3.10, 3.11, 3.12, and 3.13; verify installed C++ executable, Python wheel/console command outside the source checkout, package data, report metadata, and Docker execution.
- [x] Verified hosted pull-request workflow run `51908475062` on 26 December 2026: 59 Python tests passed on Python 3.10, 3.12, and 3.13; C++17 build and both CTest checks passed in all matrix jobs; outage and recovery report checks passed; Python/C++ baseline parity passed on Python 3.12.

- [x] Implemented the dependency-aware Python simulation engine, JSON scenario loader, CLI, and C++17 reference runner.
- [x] Corrected cross-sector city coverage to use a priority-weighted average of service-level ratios rather than adding incompatible physical units.
- [x] Added configurable priority weights and explicit display unit labels. The simulator does not convert units or perform dimensional analysis.
- [x] Added strict JSON parsing, duplicate-key rejection, finite-number validation, UTF-8 checks, display-name control-character checks, unknown-field rejection, a 1 MiB scenario limit, and a 250-service limit.
- [x] Added `--validate-only` and a formal JSON Schema for scenario authoring.
- [x] Added baseline, grid-disruption, water-disruption, and telecommunications-disruption scenarios.
- [x] Added one-at-a-time complete service outage sensitivity analysis through `--analyze-outages`.
- [x] The outage analysis ranks services by city-wide weighted coverage loss, includes downstream services whose effective availability or service coverage changes, and reports loss in percentage points.
- [x] Added tests for cascading outage rank order, deterministic results, no mutation of the input scenario, and an already-unavailable service producing no additional modeled impact.
- [x] Added JSON and text outage analysis reports and documented the limitations of this deterministic what-if method.
- [x] Added a CI smoke check that validates outage report shape, contiguous ranks, unique service IDs, and 0-100 percentage-point bounds.
- [x] Ran all 36 Python unit and integration tests successfully on Python 3.10, 3.12, and 3.13.
- [x] Built the C++17 reference application and passed both CTest smoke tests in all three matrix jobs.
- [x] Verified Python/C++ baseline metric and unit-label parity in the Python 3.12 job.
- [x] Verified hosted workflow run `51231149360` completed successfully across all three matrix jobs.
- [x] The CI run checked out the current repository on a fresh hosted runner and ran the documented test/build commands.
- [x] Added dependency-aware recovery planning with configurable repair durations, concurrent crew requirements, deterministic scheduling, task timelines, and coverage-gain estimates.
- [x] Added explicit repair-metadata validation; only services with configured repair durations become repair tasks.
- [x] Required each direct dependency's effective availability to meet its configured minimum-availability threshold before a dependent repair starts.
- [x] Added regression tests for crew limits, prerequisite cascades, threshold-based readiness, deterministic output, unconfigured repair metadata, and healthy scenarios.
- [x] Added recovery-plan text/JSON output, PowerShell examples, schema documentation, and CI checks for crew use, dependency order, and non-decreasing final coverage.
- [x] Ran all 51 Python unit and integration tests successfully on Python 3.10, 3.12, and 3.13 in workflow run `51234539946`.
- [x] Built the C++17 reference application and passed both CTest checks in all three matrix jobs in workflow run `51234539946`.
- [x] Verified seven outage-analysis cases and one dependency-aware recovery task in all three matrix jobs.
- [x] Verified Python/C++ baseline metric and unit-label parity in the Python 3.12 job.

## Recent commits pushed to `main`

- `56b93bd` `feat: analyze single-service outage cascade impact`
- `83d4c1e` `test: verify single-service outage impact analysis`
- `53820d1` `docs: explain single-service outage sensitivity analysis`
- `dbf6b0e` `ci: validate outage sensitivity report in matrix`
- `26b2eb6` `chore: tidy outage analysis implementation and plan [skip ci]`
- `4d3fedf` `feat: plan dependency-aware service recovery`
- `c22f778` `fix: require explicit repair metadata and effective dependencies`
- `c533f14` `fix: honor configured dependency thresholds in recovery plan`

Earlier implementation, validation, CI security, and documentation commits remain in the branch history.

## CUSON 1.2.0 authenticated investigation API CI verification

Pull-request workflow run `51931004348` completed with conclusion `success` on 26 December 2026 for branch head `eea2c63ce606c866822c88dd7a95fd5e0c7cf93b` (final code/docs acceptance).

- Python 3.10: 96 tests passed.
- Python 3.11: 96 tests passed.
- Python 3.12: 96 tests passed.
- Python 3.13: 96 tests passed.
- PostgreSQL 17 service: initialized successfully in all four matrix jobs.
- Alembic schema migration and `alembic check`: passed in all four matrix jobs.
- C++17 configure/build and 3/3 CTest checks: passed in all four matrix jobs.
- Installed C++ executable and Python package/report export: passed.
- Python/C++ baseline parity: passed in the Python 3.12 job.
- Docker Compose configuration validation: passed.
- Authenticated API Docker image: migrated a fresh PostgreSQL database, provisioned the first administrator in a temporary container, started the API, and completed bearer-token sign-in over HTTP.
- Existing CLI Docker image: non-root startup and JSON report smoke test passed.

Workflow: https://github.com/ATULPANDEYIITR/CUSON_Connected_Urban_Systems_Operating_Network/actions/runs/51931004348.
## CUSON 1.2.0 authenticated API validation

Pull-request workflow run `51930450408` completed with conclusion `success` on 26 December 2026 for branch head `8871a360f08758eecec5f71da90eec7751e2e56a`.

- Python 3.10: 96 tests passed.
- Python 3.11: 96 tests passed.
- Python 3.12: 96 tests passed.
- Python 3.13: 96 tests passed.
- PostgreSQL 17 service, Alembic migration, and `alembic check` schema-drift validation: passed in all four matrix jobs.
- C++17 configure/build and 3/3 CTest checks: passed in all four jobs.
- Installed C++ executable, outage and recovery smoke checks: passed.
- Python/C++ baseline metric parity: passed on Python 3.12.
- Installed Python package and report export outside the source checkout: passed.
- Docker Compose configuration: passed.
- Authenticated API Docker acceptance: migrated a fresh PostgreSQL database, created the initial administrator in a short-lived bootstrap container, started the API, completed HTTP bearer-token login, and verified the admin identity and OpenAPI routes.
- CLI Docker image: non-root startup and JSON report output passed.

Workflow: https://github.com/ATULPANDEYIITR/CUSON_Connected_Urban_Systems_Operating_Network/actions/runs/51930450408.

## CUSON 1.1.0 packaging and deployment CI

Pull-request workflow run `51912345420` completed with conclusion `success` on 26 December 2026 for branch head `df18e35db678b299dd08e06e2a6db4c6b54dc513`.

- Python 3.10: 72 tests passed.
- Python 3.11: 72 tests passed.
- Python 3.12: 72 tests passed.
- Python 3.13: 72 tests passed.
- C++17 configure/build: passed in all four matrix jobs.
- CTest: 3/3 checks passed in all four matrix jobs, including the version check.
- CMake-installed C++ executable: version and JSON smoke tests passed in all matrix jobs.
- Outage-analysis smoke validation: seven single-service cases passed in all matrix jobs.
- Recovery-plan smoke validation: one dependency-aware task passed in all matrix jobs.
- Python/C++ baseline metric parity: passed in Python 3.12.
- Installed Python package: console command worked outside the repository checkout; four packaged scenarios, report metadata, and report export passed.
- Docker: image built successfully, ran as UID/GID 10001, listed bundled scenarios, and emitted a valid JSON report.

Workflow: https://github.com/ATULPANDEYIITR/CUSON_Connected_Urban_Systems_Operating_Network/actions/runs/51912345420.
## Latest scenario-comparison CI verification

Pull request workflow run `51908475062` completed with conclusion `success` on 26 December 2026.

- Python 3.10: 59 tests passed.
- Python 3.12: 59 tests passed.
- Python 3.13: 59 tests passed.
- C++17 configure/build: passed in all three matrix jobs.
- CTest: 2/2 checks passed in all three matrix jobs.
- Outage-analysis report validation: seven cases passed in all three matrix jobs.
- Recovery-plan validation: one dependency-aware task passed in all three matrix jobs.
- Python/C++ baseline parity: passed in the Python 3.12 job.

The run is available at https://github.com/ATULPANDEYIITR/CUSON_Connected_Urban_Systems_Operating_Network/actions/runs/51908475062.
## CI verification

Workflow run `51234539946` completed with conclusion `success` on recovery-planning commit `c533f149f516fbb0e4080273240aa059ec1070d1`.

- Python 3.10: 51 tests passed.
- Python 3.12: 51 tests passed.
- Python 3.13: 51 tests passed.
- C++17 build: passed in all three matrix jobs.
- CTest: 2/2 checks passed in all three matrix jobs.
- Outage analysis report smoke check: seven cases validated in all three matrix jobs.
- Recovery plan smoke check: one dependency-aware task validated in all three matrix jobs.
- Python/C++ baseline parity: passed in the Python 3.12 job.

Earlier workflow run `51231149360` also completed successfully for the outage-analysis feature on commit `dbf6b0e4a31ee48b11d5009bb600ac7f69740149`.

- Python 3.10: 36 tests passed.
- Python 3.12: 36 tests passed.
- Python 3.13: 36 tests passed.
- C++17 build: passed in all three matrix jobs.
- CTest: 2/2 checks passed in all three matrix jobs.
- Outage analysis report smoke check: seven cases validated in all three matrix jobs.
- Python/C++ baseline parity: passed in the Python 3.12 job.

## Decisions and remaining external work

- Python is the scenario-driven implementation and accepts user-authored JSON topologies. C++17 is a dependency-free reference implementation of the built-in baseline.
- Scenario unit labels are descriptive only. Capacity and demand for a service must use the same unit. No automatic conversion is performed.
- Priority weights are user-supplied modeling assumptions, not automatically inferred criticality scores.
- Single-service outage analysis forces one service to zero availability at a time. It does not estimate probability, duration, recovery time, simultaneous-failure interactions, financial loss, or real-world risk.
- Recovery planning creates tasks only for services with explicit repair-duration metadata and independent availability below 100%. It follows configured dependency minimum-availability thresholds and uses a deterministic greedy heuristic, not a proven optimal schedule.
- Recovery results assume fixed uninterrupted tasks and abstract crews. Travel, shifts, fatigue, spare parts, partial repairs, uncertainty, and geographic constraints are not modeled.
- Sample scenario values are synthetic and are not forecasts or actual city measurements.
- The supported deployment targets are a local Python installation, a packaged wheel, a non-root Docker container, and the separately installed C++ reference binary. No hosted web service, database, live sensor integration, or operational control plane is included.
- [ ] Create an annotated backup tag and release tag. The available GitHub integration exposes ref reads and branch updates but no tag-creation operation. The original state remains preserved by `backup-before-agent`.
