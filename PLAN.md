# CUSON implementation plan

## Purpose

CUSON (Connected Urban Systems Operating Network) models how essential city services depend on one another. It calculates service-level capacity coverage and downstream impacts when an upstream service is degraded. The implementation is deterministic and runs locally without external services.

## Definition of done

- [x] Provide a documented domain model for urban services and directed service dependencies.
- [x] Validate scenario structure, identifiers, sectors, numeric ranges, supported fields, dependency references, duplicate dependencies, and cycles.
- [x] Reject duplicate JSON keys, non-standard numeric constants, malformed UTF-8, control characters in display names, and oversized scenario files.
- [x] Calculate dependency cascades in a deterministic topological order.
- [x] Report per-service availability, available capacity, delivered demand, unit labels, service coverage, priority weight, and health status.
- [x] Calculate city-wide coverage as a configurable priority-weighted average of service coverage ratios, avoiding sums across incompatible physical units.
- [x] Provide a machine-readable JSON Schema for scenario authoring.
- [x] Provide baseline, power, water, and telecommunications disruption scenarios with explicit descriptive units.
- [x] Provide Python CLI text and JSON output, validation-only mode, useful errors, and non-zero exit codes.
- [x] Analyze one-at-a-time complete service outages, quantify downstream availability changes, and rank city-wide coverage loss without estimating event probability.
- [x] Build deterministic crew-constrained recovery schedules with repair-duration metadata, upstream prerequisites, timeline and coverage-gain reporting.
- [x] Compare two validated scenarios by service ID, report dimensionless coverage and availability changes, and identify services added or removed from the candidate portfolio.
- [x] Package the Python application as a pure-Python wheel with a `cuson` console entry point and bundled example scenarios/schema.
- [x] Add scenario catalog listing, atomic UTF-8 report export, and opt-in run metadata with input SHA-256 hashes.
- [x] Provide a non-root Docker image, installable Python CLI, CMake-installed C++ reference executable, and installation, architecture, security, and deployment documentation.
- [x] Add CI checks for installed-package use outside the checkout, packaged scenario resources, report export, and container execution.
- [x] Add Argon2-backed named-user authentication, short-lived JWT access tokens, logout/password-change revocation, and PostgreSQL-backed failed-login throttling.
- [x] Add server-enforced administrator, investigator, analyst, and viewer permissions with investigator case scoping and administrator-only user provisioning/assignment.
- [x] Add PostgreSQL case records, optimistic case updates, status transitions, append-only note/analysis endpoints, persisted simulation snapshots/results, and audit history.
- [x] Add Alembic migrations, one-time first-administrator bootstrap, API health/readiness routes, Docker Compose PostgreSQL/API services, and a non-root API image.
- [x] Pass PostgreSQL-backed API integration tests and CI migration, RBAC, package, and API container checks on the final branch head (workflow run `51930450408`).
- [x] Keep a dependency-free C++17 reference simulation buildable with CMake and aligned with the Python baseline metric and unit labels.
- [x] Add unit, CLI integration, and C++ smoke tests.
- [x] Add automated CI for Python 3.10, 3.11, 3.12, and 3.13; C++ build; CTest; and cross-language metric parity.
- [x] Pin third-party GitHub Actions by immutable commit SHA, disable persisted checkout credentials, and apply a timeout/concurrency policy.
- [x] Document setup, usage, scenario schema, units, model assumptions, configuration, deployment, and troubleshooting.
- [x] Verify a fresh hosted GitHub Actions checkout can execute the README-aligned Python tests, CMake configure/build, CTest, and CLI parity steps.
- [x] Verify the final CI-hardening commit's workflow run 51229821128 completed successfully.
- [x] Verify 36 Python tests on Python 3.10, 3.12, and 3.13, C++ build and CTest, and outage analysis report validation in workflow run 51231149360.
- [x] Verify 51 Python tests on Python 3.10, 3.12, and 3.13, C++ build and CTest, seven outage cases, dependency-aware recovery scheduling, and Python/C++ parity in workflow run 51234539946.
- [x] Verify 72 Python tests on Python 3.10, 3.11, 3.12, and 3.13; C++17 build; 3/3 CTest checks; CMake-installed C++ binary; Python/C++ parity; packaged CLI/report export; and non-root Docker deployment in workflow run 51912345420.
- [ ] Create an annotated backup tag and release tag. The connected GitHub actions do not expose a tag-creation operation; the original state remains preserved in branch `backup-before-agent`.

## Prioritized milestones

1. **Core simulation:** validated scenario models, dependency graph evaluation, example scenarios, and C++ reference runner. Complete.
2. **Model integrity:** priority-weighted cross-sector coverage, explicit unit labels, strict parsing, bounded input, and JSON Schema. Complete.
3. **Scenario coverage:** power, water, and telecom disruption examples with downstream cascade regression tests. Complete.
4. **Resilience sensitivity:** one-at-a-time complete outage analysis, ranked impact reports, and downstream affected-service details. Implemented and covered by tests.
5. **Recovery planning:** deterministic crew-constrained repair scheduling with upstream prerequisites and marginal coverage-gain ranking. Implemented and covered by tests.
6. **Scenario comparison:** baseline-to-candidate comparison, dimensionless service deltas, and explicit portfolio additions/removals. Implemented and covered by tests.
7. **CLI packaging:** installable console command, bundled scenario catalog, audited report export, and non-root CLI Docker image. Verified in hosted CI.
8. **Investigation API:** named-user authentication, Argon2 password storage, token revocation, role permissions, PostgreSQL case workflow, analysis snapshots, and audit events. Implemented and verified in CI.
9. **Deployment and quality gates:** Python 3.10/3.11/3.12/3.13 (96 tests each), Alembic migration/schema check, C++ build/CTest, installed CLI/C++ binaries, fresh PostgreSQL bootstrap, API HTTP login, and Docker image validation. Passed in workflow run `51930450408`.
10. **CI security:** immutable action references, least-privilege checkout, timeout, and concurrency controls. Existing checks retained.
11. **External release operation:** Git tag and GitHub release remain uncreated; the connected GitHub write operations do not expose tag/release creation.

## Model assumptions

- `availability` is a fraction between 0 and 1 describing a service's independent operating availability.
- A dependency specifies the minimum upstream availability needed for full downstream operation.
- If upstream availability is below that threshold, downstream availability is multiplied by `upstream / threshold`; multiple dependency effects multiply.
- Available capacity is `capacity * effective_availability`.
- Delivered service is the lesser of demand and available capacity. A zero-demand service has 100% coverage.
- `unit` is a display label. Capacity, demand, and delivered values for a service must use the same unit; the simulator does not convert or validate physical dimensions.
- A service's coverage is delivered service divided by its own demand. City-wide coverage is the priority-weighted average of these service ratios, so quantities with different physical units are not added.
- `priority_weight` is between 0.01 and 100.0 and defaults to 1.0. It is a user-supplied modeling assumption, not an automatically inferred criticality score.
- Mean effective availability is reported separately from weighted service coverage.
- Status thresholds are healthy (at least 90%), degraded (at least 60% and below 90%), and critical (below 60%) using the weighted service coverage score.
- Scenario JSON is limited to 1 MiB and 250 services. Unsupported properties, duplicate keys, and control characters in display names are rejected.
- Single-service outage analysis sets one service's independent availability to zero at a time. It quantifies modeled sensitivity under the scenario assumptions and does not estimate probability, duration, recovery time, simultaneous-failure interactions, or real-world risk.
- Recovery planning creates a repair task only for a service below 100% independent availability with an explicit `repair_duration_hours` value between 0.01 and 720.0. `repair_crews_required` defaults to 1 for configured tasks and must be an integer from 1 to 20.
- A repair task can start only after every direct dependency's effective availability meets that dependency edge's configured `minimum_availability` threshold, including any upstream dependency cascade. A degraded upstream service without repair-time metadata blocks dependent tasks only when its effective availability falls below the required threshold.
- The planner uses a deterministic greedy heuristic based on modeled city-wide coverage gain per crew-hour; it does not prove schedule optimality.
- Recovery estimates assume uninterrupted repairs, fixed task durations, abstract crews, and no travel, shifts, fatigue, inventory, uncertainty, partial repairs, or geographic constraints. Marginal coverage gains for concurrent tasks are not additive.
- Example scenarios are synthetic demonstrations, not empirical forecasts or measurements from a real city.
- The tool is a planning aid, not a live city control system, operational forecast, or safety-certified system. It uses user-supplied scenario data and does not connect to sensors or dispatch infrastructure.
