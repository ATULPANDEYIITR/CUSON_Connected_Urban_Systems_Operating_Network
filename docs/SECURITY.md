# CUSON security notes

## Scope

CUSON 1.2.0 includes an optional authenticated FastAPI service and PostgreSQL investigation database alongside its offline CLI. The API is a single-tenant case-management service, not a live control system or safety-certified application. It does not ingest sensor feeds, issue commands to infrastructure, or connect to dispatch networks.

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

## Authentication, authorization and secrets

- Named-user passwords are hashed using Argon2; plaintext passwords are never stored.
- JWT access tokens are signed with HS256, expire after a configurable 5-60 minutes, and are checked against the current database user and token version on every request.
- Logout, password changes/resets, role changes, and account deactivation revoke existing tokens by incrementing the user's token version.
- The JWT secret is required from `CUSON_JWT_SECRET` and must contain at least 32 characters. Generate a random key; do not reuse the sample value.
- Sign-in throttling is stored in PostgreSQL and keyed by an HMAC of normalized username and client address. The default threshold is eight failures per 15-minute window.
- There is no public self-registration. Only administrators can provision users and assign roles.
- The initial administrator is created by an explicit one-time bootstrap command only when the users table is empty. Compose runs this in a short-lived bootstrap profile; the bootstrap password is not passed to the long-running API service. No default account or password is included.
- Role checks are enforced server-side. Investigators can change only cases they created or were assigned. Analysts can append analyses but not edit case metadata. Viewers are read-only.
- No CORS origins are enabled by default. Place the API behind a trusted HTTPS reverse proxy for remote access; do not expose it directly to the public internet.
- Do not commit real credentials to `.env`, scenario files, Docker images, CI output, or source control. Use a deployment secret manager outside local development.

The CLI simulation still runs without credentials or a network connection. The API requires a PostgreSQL connection.

## Container and database boundary

Both the CLI and API Docker images run as UID/GID 10001. The Compose stack binds PostgreSQL and the API port to loopback by default. The PostgreSQL volume persists data across normal container restarts. The API container does not automatically migrate the database or create the first administrator. Back up the PostgreSQL volume using `pg_dump` and test restores before upgrades.

For controlled production environments, pin the base image by digest in the consuming build pipeline, scan the resulting image and dependencies, retain the image digest, and rebuild on a managed patch cadence. The repository's Dockerfile uses the mutable `python:3.13-slim` tag for maintainable updates; it is not an immutable image pin.

## Operational safety

All outputs depend on user-supplied scenario capacities, demand, dependencies, thresholds, repair durations, crew counts, and priority weights. The application does not validate the empirical accuracy of those assumptions.

- A one-at-a-time outage analysis is not a probability model or comprehensive risk assessment.
- A recovery plan is a greedy heuristic, not an optimized work order.
- A scenario comparison is affected by differences in service membership and priority weights.
- Unit labels are not dimensionally validated or converted.
- The API is single-tenant. It has no organization isolation, MFA, SSO, external identity provider, or self-service password recovery in this release; password resets are administrator-managed.
- Notes, case analysis inputs/results, and case audit records have no mutation routes. Database administrators can still modify database contents; restrict direct database access.
- The application does not encrypt case JSON at the field level. Protect PostgreSQL storage, backups, environment secrets, and network transport using infrastructure controls.
- No output should be connected directly to live infrastructure controls.

Require qualified domain review of inputs and interpretations before using results in formal planning. Do not use the simulator as the sole basis for clinical, emergency, transport, utility, or public-safety decisions.

## Security reporting

Report suspected vulnerabilities through the repository's enabled private vulnerability reporting mechanism when available; otherwise contact the repository owner privately. Do not publish sensitive scenario files, operational network diagrams, credentials, or infrastructure-specific weakness details in public issues.
