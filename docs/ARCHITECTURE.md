# CUSON architecture

## Product boundary

CUSON has two application profiles. The offline Python CLI and C++17 baseline reference preserve the original deterministic simulation workflow. The optional FastAPI application adds named-user authentication, role-based access, and PostgreSQL persistence for investigation cases and analysis snapshots. The API wraps existing simulation engines but does not connect to live city assets, sensors, dispatch systems, or control networks.

## Runtime components

| Component | Responsibility |
|---|---|
| `main.py` | Source-checkout entry point |
| `cuson/cli.py` | Argument parsing, command routing, output selection, and exit codes |
| `cuson/models.py` | Immutable domain types and scenario validation |
| `cuson/io.py` | Bounded JSON parsing, scenario catalog, report rendering, metadata, and atomic output |
| `cuson/engine.py` | Dependency evaluation, simulation, outage sensitivity, and recovery scheduling |
| `cuson/comparison.py` | Baseline-to-candidate comparison using service IDs and dimensionless metrics |
| `cuson/data/scenarios` | Bundled examples included in the wheel and Docker image |
| `schemas/scenario.schema.json` | Authoring schema for scenario JSON |
| `tests` | Unit tests, CLI integration tests, and package-data checks |
| `main.cpp` | Independent C++17 baseline implementation |
| `cuson/api` | FastAPI routers, Argon2/JWT authentication, RBAC, case workflow, audit, and PostgreSQL persistence |
| `migrations` | Alembic versioned PostgreSQL schema |

## Request flow

1. The CLI resolves an explicitly supplied scenario path or the bundled default.
2. The loader reads at most 1 MiB, decodes UTF-8, parses strict JSON, and validates the domain objects.
3. The engine evaluates dependencies in deterministic topological order.
4. The selected analysis produces an immutable report object.
5. The renderer creates text or JSON output. Optional run metadata hashes each exact scenario input.
6. When `--output` is supplied, the report is written to a temporary file in the destination directory, flushed, and atomically moved into place. Input scenario paths are protected from being selected as report destinations.

## Core model

Each service has capacity, demand, independent availability, unit label, priority weight, and zero or more dependencies. A dependency specifies the minimum upstream effective availability required by its consumer.

The engine calculates effective availability in dependency order. Available capacity is capacity multiplied by effective availability. Delivered service is the lesser of demand and available capacity. Service coverage is delivered service divided by service demand; zero-demand services are treated as fully covered.

The city-wide coverage value is the priority-weighted average of service coverage ratios. It does not add unlike physical quantities. Unit labels are descriptive only; the application does not convert units or verify dimensional consistency.

## Analysis modes

- **Simulation:** evaluate a single scenario.
- **Outage sensitivity:** set one service's independent availability to zero at a time and rank the modeled city-coverage loss.
- **Recovery planning:** schedule configured repairs using dependency thresholds and a greedy crew-constrained heuristic.
- **Scenario comparison:** compare service coverage and effective availability across two scenario files, matched by service ID; identify added and removed services.

Each method has documented assumptions and limitations. These analyses are deterministic transformations of user-supplied inputs, not calibrated forecasts or operational instructions.

## Packaging and deployment

The project is built with setuptools. The default install is the standard-library-only CLI; the `api` extra installs FastAPI, SQLAlchemy, Psycopg 3, Alembic, PyJWT, pwdlib/Argon2, Uvicorn, and multipart form support. The API uses synchronous SQLAlchemy sessions with PostgreSQL and one request-scoped database session per request. Alembic owns schema evolution; application startup does not create or mutate the schema.

The API persists users, cases, case notes, analyses, audit events, and login throttle state. Scenario inputs and resulting reports are stored as JSON/JSONB snapshots. Investigator case visibility is scoped to cases they created or were assigned; analyst and viewer access is read-only except analysts can append analyses. The API is intentionally single-tenant in this release.

The Python CLI and API use separate non-root Docker images. Docker Compose supplies PostgreSQL and the API service. The API image does not automatically migrate the database or create the first administrator; those are explicit deployment steps. See [DEPLOYMENT.md](DEPLOYMENT.md) and [API.md](API.md).

## Design constraints

- Standard-library-only Python CLI runtime.
- Optional API runtime with explicit PostgreSQL, authentication, and network dependencies.
- No database schema creation or default user provisioning on API startup.
- Bounded scenario input and bounded domain collection size.
- Explicit scenario assumptions rather than inferred priorities or risks.
- Backward-compatible report structures unless the caller opts into `run_metadata`.
- Deterministic ordering for simulation and analysis results.
