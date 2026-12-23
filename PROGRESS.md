# CUSON progress

## Current state

- Main branch contains the single-service outage sensitivity feature, tests, documentation, CI smoke checks, and a final cleanup.
- Feature implementation commit: `56b93bd78a3dc69a3b24d4f5e09c7a4c70690c2a`.
- Regression test commit: `83d4c1e394e17515d9feaf67db2fd25aac1a0601`.
- Documentation commit: `53820d1cc9d733030462191888d26f65581329de`.
- CI validation commit: `dbf6b0e4a31ee48b11d5009bb600ac7f69740149`.
- Cleanup commit: `26b2eb6eddb2daf8cfd1cb1ef0a1fc4bff8166d2`.
- The original repository state remains preserved by branch `backup-before-agent`, which points to original commit `5aa51533f91df382203f5ae2cfe5b9460a2455d7`.

## Completed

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

## Recent commits pushed to `main`

- `56b93bd` `feat: analyze single-service outage cascade impact`
- `83d4c1e` `test: verify single-service outage impact analysis`
- `53820d1` `docs: explain single-service outage sensitivity analysis`
- `dbf6b0e` `ci: validate outage sensitivity report in matrix`
- `26b2eb6` `chore: tidy outage analysis implementation and plan [skip ci]`

Earlier implementation, validation, CI security, and documentation commits remain in the branch history.

## CI verification

Workflow run `51231149360` completed with conclusion `success` on feature/CI commit `dbf6b0e4a31ee48b11d5009bb600ac7f69740149`.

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
- Sample scenario values are synthetic and are not forecasts or actual city measurements.
- Hosted deployment is not applicable to this offline CLI project. CI is the automated validation target.
- [ ] Create an annotated backup tag and release tag. The available GitHub integration exposes ref reads and branch updates but no tag-creation operation. The original state remains preserved by `backup-before-agent`.
