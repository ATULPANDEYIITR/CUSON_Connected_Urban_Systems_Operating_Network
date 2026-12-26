# CUSON security notes

## Scope

CUSON is an offline planning simulator. It is not an authenticated multi-user service, a live control system, or a safety-certified application. It does not open network listeners, ingest sensor feeds, issue commands to infrastructure, or store data in a remote service.

## Input handling

- Scenario files are limited to 1 MiB.
- UTF-8 decoding is strict.
- Duplicate JSON object keys are rejected.
- Non-standard non-finite JSON constants are rejected.
- Numeric domain values must be finite and within defined bounds.
- Unsupported fields, unknown dependencies, duplicate service/dependency IDs, self-dependencies, and dependency cycles are rejected.
- Service IDs and display text are validated before simulation.
- Scenario graphs are limited to 250 services.

Treat scenario files as untrusted input even when they come from a known collaborator. Keep scenario files in directories with appropriate filesystem permissions.

## Output handling

- Reports contain scenario-derived operational assumptions and may be sensitive in a real planning context. Store them in access-controlled locations.
- `--output` writes to a temporary file in the destination directory and uses atomic replacement after a successful write.
- The CLI rejects a report path that resolves to one of its scenario inputs.
- Use `--include-metadata` to record UTC generation time, CUSON/Python version, input filenames, input sizes, and SHA-256 hashes.
- Hashes provide byte-level input identity, not evidence of source authenticity or factual correctness.

## Secrets and network use

The runtime has no credentials, API keys, network integrations, or environment variables. Do not add secrets to scenario files or commit local `.env` files. The repository ignore rules exclude local environment files.

Build tooling and Docker image retrieval may require network access during installation or image construction. The installed application does not require network access to perform simulations.

## Container boundary

The supplied Dockerfile runs the application under UID/GID 10001 and does not run the simulator as root. Bind-mounted inputs can be mounted read-only. The default application process needs write permission only when a report destination is selected.

For controlled production environments, pin the base image by digest in the consuming build pipeline, scan the resulting image and dependencies, retain the image digest, and rebuild on a managed patch cadence. The repository's Dockerfile uses the mutable `python:3.13-slim` tag for maintainable updates; it is not an immutable image pin.

## Operational safety

All outputs depend on user-supplied scenario capacities, demand, dependencies, thresholds, repair durations, crew counts, and priority weights. The application does not validate the empirical accuracy of those assumptions.

- A one-at-a-time outage analysis is not a probability model or comprehensive risk assessment.
- A recovery plan is a greedy heuristic, not an optimized work order.
- A scenario comparison is affected by differences in service membership and priority weights.
- Unit labels are not dimensionally validated or converted.
- No output should be connected directly to live infrastructure controls.

Require qualified domain review of inputs and interpretations before using results in formal planning. Do not use the simulator as the sole basis for clinical, emergency, transport, utility, or public-safety decisions.

## Security reporting

Report suspected vulnerabilities through the repository's enabled private vulnerability reporting mechanism when available; otherwise contact the repository owner privately. Do not publish sensitive scenario files, operational network diagrams, credentials, or infrastructure-specific weakness details in public issues.
