# CUSON progress

## Current state

- Current `main` head at this log update: `95e3ce4d9359c8121186887ce1306cbd307726f0`.
- Latest application and documentation commit: `6fae8f892c554b430a6444a17a89f1bd6448d4ee`.
- Latest CI-hardening commit: `694243a998cd8be9061bea87a618a7cd49b2dd14`.
- The original repository state is preserved by branch `backup-before-agent`, which points to original commit `5aa51533f91df382203f5ae2cfe5b9460a2455d7`.
- The local execution environment cannot resolve `github.com`; direct local clone commands were unavailable. GitHub Actions successfully checked out the repository into a fresh runner workspace and ran the build and test commands against the committed source.

## Completed

- [x] Verified that the connected account has admin and push permissions and identified `main` as the default branch.
- [x] Created and pushed `backup-before-agent` at the original main commit.
- [x] Implemented the dependency-aware Python simulation engine, JSON scenario loader, CLI, and C++17 reference runner.
- [x] Corrected cross-sector city coverage to use a priority-weighted average of service-level ratios rather than adding incompatible physical units.
- [x] Added configurable priority weights and explicit unit labels. The simulator labels units but does not convert or perform dimensional analysis.
- [x] Added strict JSON parsing, duplicate-key rejection, finite-number validation, UTF-8 checks, display-name control-character checks, unknown-field rejection, a 1 MiB scenario limit, and a 250-service limit.
- [x] Added `--validate-only` and a formal JSON Schema for scenario authoring.
- [x] Added baseline, grid-disruption, water-disruption, and telecommunications-disruption scenarios.
- [x] Added 29 Python unit and CLI tests covering validation, dependency cascades, weighted coverage, units, and sample scenarios.
- [x] Built the C++17 application and passed both CTest smoke tests in the Python 3.10, 3.12, and 3.13 CI matrix.
- [x] Verified Python/C++ baseline report parity for overall metrics, per-service coverage, availability, and unit labels.
- [x] Verified a fresh GitHub Actions checkout of the repository, followed by the README-aligned Python tests, CMake configure/build, CTest, and CLI parity check.
- [x] Pinned GitHub Actions dependencies to immutable commit SHAs and disabled persisted checkout credentials in CI.
- [x] Added a concurrency group and a 10-minute job timeout.
- [x] Verified final hosted workflow run `51229821128` on CI-hardening commit `694243a998cd8be9061bea87a618a7cd49b2dd14` completed successfully.
- [x] Scanned repository text files for common credential patterns earlier in the implementation; no matches were reported.

## Recent commits pushed to `main`

- `63132d3` `fix: calculate city coverage across unlike service units`
- `4f2406e` `feat: add strict scenario validation and safe JSON parsing`
- `dfdefaf` `test: verify weighted coverage and strict scenario validation`
- `036d462` `docs: explain weighted coverage and strict scenario contracts`
- `fb60fde` `feat: label service capacities with explicit units`
- `1b589b0` `docs: document service units and cross-language validation`
- `53e1476` `feat: add water and telecom disruption scenarios`
- `6fae8f8` `docs: describe multi-scenario library and regression coverage`
- `694243a` `ci: pin actions and restrict checkout credentials`
- `95e3ce4` `docs: record refinement results and CI security controls [skip ci]`

Earlier initialization, feature, test, CI, and documentation commits remain in the branch history.

## CI findings and corrections

- Workflow run `51229509039` failed on commit `53e147665ca756d21fd8eaf8627c2312336a3291` because two negative tests used escaped text instead of actual control characters and invalid bytes.
- The fixtures were corrected to use `chr(10)`, `chr(27)`, and `bytes([255, 254])`.
- The corrected source passed all 29 Python tests across Python 3.10, 3.12, and 3.13. C++ build, CTest, and cross-language parity also passed in workflow run `51229684327`.
- The final CI-hardening commit passed all matrix jobs, C++ build/CTest, and cross-language parity in workflow run `51229821128`.

## Decisions and remaining external work

- Python is the scenario-driven implementation and accepts user-authored JSON topologies. C++17 is a dependency-free reference implementation of the built-in baseline.
- Scenario unit labels are descriptive only. Capacity and demand for a service must use the same unit. No automatic conversion is performed.
- Priority weights are user-supplied modeling assumptions, not automatically inferred criticality scores.
- Sample scenarios contain synthetic values and are not forecasts or actual city measurements.
- Hosted deployment is not applicable to this offline CLI project. CI is the automated validation target.
- [ ] Create an annotated backup tag and release tag. The available GitHub integration exposes ref reads and branch updates but no tag-creation operation. The original state remains preserved by `backup-before-agent`.
- A manual local `git clone` could not be run from this isolated environment; the successful hosted CI checkout provides fresh-workspace verification of setup, build, and test commands.
