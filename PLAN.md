# CUSON implementation plan

## Purpose

CUSON (Connected Urban Systems Operating Network) models how essential city services depend on one another. It calculates available service capacity, demand coverage, and downstream impacts when an upstream service is degraded. The implementation is deterministic and runs locally without external services.

## Definition of done

- [x] Provide a documented domain model for urban services and directed service dependencies.
- [x] Validate scenario structure, identifiers, sectors, numeric ranges, dependency references, duplicate dependencies, and cycles.
- [x] Calculate dependency cascades in a deterministic topological order.
- [x] Report per-service availability, available capacity, demand delivered, demand coverage, and health status.
- [x] Provide baseline and grid-disruption scenario files.
- [x] Provide Python CLI text and JSON output with useful error messages and non-zero exit codes.
- [x] Keep a dependency-free C++17 reference simulation buildable with CMake.
- [x] Add unit, CLI integration, and C++ smoke tests.
- [x] Add automated CI for Python tests, C++ build, and CTest.
- [x] Document setup, usage, scenario schema, model assumptions, configuration, deployment, and troubleshooting.
- [ ] Verify a fresh clone from GitHub and README-only setup. The execution environment cannot make outbound GitHub connections; verify from a network-enabled runner.
- [x] Verify the hosted GitHub Actions run reports success before considering a release. Run 51227668286 passed on commit 65cd096a53fc51eecc6ca86e68d6def916e00f42.
- [ ] Create an annotated backup tag and release tag. The connected GitHub actions do not expose a tag-creation operation; the original state is preserved in backup branch `backup-before-agent`.

## Prioritized milestones

1. **Core simulation:** implement validated scenario models, dependency graph evaluation, sample scenarios, and the C++ reference runner. Complete.
2. **Quality gates:** add Python validation/integration tests, CTest smoke tests, and CI workflow. Local checks and hosted CI complete.
3. **Operations documentation:** complete README, changelog, environment example, and progress log. Complete.
4. **Release verification:** fresh-clone README-only execution and Git tag creation remain blocked by the current execution environment and connector capabilities.

## Model assumptions

- `availability` is a fraction between 0 and 1 describing a service's independent operating availability.
- A dependency specifies the minimum upstream availability needed for full downstream operation.
- If upstream availability is below that threshold, downstream availability is multiplied by `upstream / threshold`; multiple dependency effects multiply.
- Available capacity is `capacity * effective_availability`.
- Delivered service is the lesser of demand and available capacity. Demand coverage is 1.0 for a service with zero demand.
- Aggregate demand coverage is total delivered demand divided by total demand. Status thresholds are healthy (at least 90%), degraded (at least 60% and below 90%), and critical (below 60%).
- The tool is a planning aid, not a live city control system, operational forecast, or safety-certified system. It uses user-supplied scenario data and does not connect to sensors or dispatch infrastructure.
