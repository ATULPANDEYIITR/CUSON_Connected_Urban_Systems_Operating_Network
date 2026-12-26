# CUSON deployment guide

CUSON 1.2.0 provides an offline command-line planning application and an optional authenticated investigation API. The CLI does not require a database or network connection at runtime. The API profile requires PostgreSQL, named-user credentials, and a JWT signing key. Supported deployments are an isolated Python installation, the CLI Docker image, or the PostgreSQL/API Docker Compose stack.

## Supported runtime

- Python 3.10 or newer.
- Windows PowerShell, Linux, and macOS.
- Docker Engine or Docker Desktop for container deployment.
- CMake 3.20+ and a C++17 compiler are needed only for the optional C++ reference executable.

The offline CLI uses only the Python standard library. The optional API profile installs FastAPI, SQLAlchemy, Psycopg 3, Alembic, PyJWT, pwdlib/Argon2, Uvicorn, and multipart form support through the `api` extra; the `test` extra adds HTTPX for API integration tests. Package builds use the setuptools backend declared in `pyproject.toml`.

## Install from a local checkout

### Windows PowerShell

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install .
cuson --version
cuson --list-scenarios
cuson
```

Use `py -3.10`, `py -3.12`, or another supported interpreter where needed. If PowerShell blocks virtual-environment activation, invoke the environment directly:

```powershell
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\cuson.exe --version
```

### Linux and macOS

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install .
cuson --version
cuson --list-scenarios
cuson
```

Installing the project creates the `cuson` console command. The example scenario JSON files are included as package data, so the installed application does not need the repository checkout to run its default scenario or list the bundled scenarios.

## Build a wheel

From the repository root:

```bash
python -m pip wheel --no-deps . --wheel-dir dist
```

Install a built wheel into an isolated environment:

```bash
python -m pip install --no-deps dist/cuson-1.2.0-py3-none-any.whl
cuson --version
```

The wheel is pure Python and contains the packaged JSON example scenarios and scenario schema. The C++ reference executable is built separately with CMake.


## Install the C++ reference executable

The C++ program can be installed separately from the Python package:

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel
ctest --test-dir build --output-on-failure
cmake --install build --prefix ./install
./install/bin/cuson --version
./install/bin/cuson --json
```

On Windows PowerShell:

```powershell
cmake -S . -B build
cmake --build build --config Release
ctest --test-dir build --output-on-failure
cmake --install build --prefix .\install
.\install\bin\cuson.exe --version
```

The C++ executable is a reference implementation of the built-in baseline. Scenario JSON loading, catalog listing, comparison, outage analysis, and recovery scheduling are provided by the Python command.

## PostgreSQL and authenticated API

The API is an optional application profile. It requires PostgreSQL 17 or later and the `api` dependency extra. The example Compose deployment binds both PostgreSQL and API ports to `127.0.0.1`; configure a trusted HTTPS reverse proxy before allowing remote access.

### Configure secrets

Copy the environment template:

```powershell
Copy-Item .env.example .env
```

Generate two independent random hexadecimal values (the database password can be used directly in the example connection URL because it contains only hex characters):

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
python -c "import secrets; print(secrets.token_hex(32))"
```

Put the first value in `POSTGRES_PASSWORD` and the second in `CUSON_JWT_SECRET`. Replace the initial administrator display name, username, and password. Keep `.env` out of source control.

### Start PostgreSQL and build the API

```powershell
docker compose build api
docker compose up -d db
docker compose run --rm api alembic upgrade head
docker compose --profile bootstrap run --rm bootstrap
docker compose up -d api
docker compose ps
```

The bootstrap profile runs a short-lived container with the initial administrator credentials; those variables are not passed into the long-running API container. The command succeeds only when the database contains no users. There are no default credentials. After bootstrap, remove or clear all `CUSON_BOOTSTRAP_ADMIN_*` values from `.env`.

The API is available locally at:

- Interactive documentation: `http://127.0.0.1:8000/api/docs`
- Readiness: `http://127.0.0.1:8000/health/ready`
- Liveness: `http://127.0.0.1:8000/health/live`

See [API.md](API.md) for login, role permissions, user provisioning, case management, analysis storage, and audit endpoints.

### User administration and first sign-in

Sign in using the bootstrap administrator at `POST /api/v1/auth/token` with form-encoded username and password. Use the returned bearer token to create investigator, analyst, and viewer accounts through `POST /api/v1/users`. Role changes and account deactivation revoke existing tokens.

### Migrations, backups and upgrades

Back up PostgreSQL before applying a migration:

```bash
docker compose exec -T db pg_dump -U cuson -d cuson > cuson-backup.sql
docker compose run --rm api alembic upgrade head
```

Restore a backup only after stopping writes and confirming the target database:

```bash
cat cuson-backup.sql | docker compose exec -T db psql -U cuson -d cuson
```

The named Docker volume `cuson-postgres-data` persists when containers are stopped or recreated. `docker compose down -v` deletes that volume and therefore deletes the database. Do not use `-v` unless permanent deletion is intended.

The Compose file exposes PostgreSQL only on loopback. Use a private network and a managed secret store in production. Terminate TLS at a trusted reverse proxy, keep API/DB ports private, restrict PostgreSQL administration, and test backups/restores. Do not expose the API directly to the public internet.

## Docker deployment

Build the image:

```bash
docker build -t cuson:1.2.0 .
```

Run the built-in baseline:

```bash
docker run --rm cuson:1.2.0 --format json
```

List the bundled scenarios:

```bash
docker run --rm cuson:1.2.0 --list-scenarios
```

To use a custom scenario and write a report to a host-mounted directory, create local input and output directories first. The container runs as UID/GID 10001 rather than root. The mounted output directory must be writable by that identity (or the container must be run with a suitable non-root UID/GID for the host).

```bash
docker run --rm \
  --mount type=bind,src="$(pwd)/scenarios",dst=/workspace/scenarios,readonly \
  --mount type=bind,src="$(pwd)/reports",dst=/workspace/reports \
  cuson:1.2.0 \
  --scenario /workspace/scenarios/grid-disruption.json \
  --plan-recovery --crews 2 --format json --include-metadata \
  --output /workspace/reports/recovery.json
```

For a custom topology comparison:

```bash
docker run --rm \
  --mount type=bind,src="$(pwd)/scenarios",dst=/workspace/scenarios,readonly \
  cuson:1.2.0 \
  --scenario /workspace/scenarios/default.json \
  --compare-with /workspace/scenarios/grid-disruption.json \
  --format json --include-metadata
```

Use a reviewed Python base-image digest and a controlled image rebuild cadence for regulated or tightly controlled deployment environments. The Dockerfile uses the maintained `python:3.13-slim` tag so routine security updates can be received when the image is rebuilt; the tag is not an immutable supply-chain pin.

## Reports and operational records

CUSON can write text or JSON reports to a file. Output is written to a temporary file in the destination directory and atomically replaces the target after a successful write. The destination directory must already exist.

```bash
cuson --scenario scenarios/grid-disruption.json \
  --plan-recovery --crews 2 --format json \
  --include-metadata --output reports/grid-recovery.json
```

With `--include-metadata`, the report includes application version, analysis mode, UTC generation time, Python runtime version, and SHA-256 hashes and sizes of input scenario files. Store the original scenario files alongside reports when long-term auditability is required. A SHA-256 digest identifies the exact file bytes; it does not prove that the input data is accurate or authorized.

Do not direct report output to an input scenario path. CUSON rejects this to prevent accidental destruction of source scenarios.

## Upgrade and rollback

For a checkout-based installation, activate the same virtual environment and run:

```bash
python -m pip install --upgrade .
cuson --version
```

To roll back, check out the intended reviewed commit or install the previously retained wheel in the same environment. Preserve scenario inputs and report artifacts separately from the application installation.

For Docker, use immutable image tags for each approved build, such as `cuson:1.2.0`, and retain the prior image until the new image has passed acceptance testing.

## Operations and limitations

- CUSON performs no live sensor ingestion, remote command, dispatch, or infrastructure control.
- Scenario values and repair assumptions are supplied by the scenario author.
- Physical units are display labels; CUSON does not convert units or validate dimensional compatibility.
- Outage sensitivity is a deterministic one-at-a-time what-if exercise, not an outage probability.
- Recovery planning is a greedy scheduling heuristic, not a proven optimal plan or an operational work order.
- Scenario comparison uses dimensionless coverage and availability ratios. City-wide values are affected by service membership and priority weights.
- The optional API is single-tenant and does not provide organization-level isolation, MFA, SSO, live sensor ingestion, or infrastructure control.

Before using results in formal planning, have domain owners review scenario assumptions, units, dependency thresholds, service priorities, and data provenance. Do not use CUSON output as the sole basis for emergency, clinical, utility, transport, or public-safety decisions.

## Troubleshooting

- **`cuson` is not found:** activate the virtual environment or invoke its Scripts/bin directory command directly.
- **No scenarios appear after installation:** verify that the wheel was built from the intended version and includes `cuson/data/scenarios`.
- **Permission denied writing a report:** create the destination directory and grant write permission to the runtime identity.
- **Docker cannot read a scenario:** bind-mount the host directory read-only and use the path inside the container.
- **A report cannot be written:** check that the destination directory exists and is writable, and that the path does not resolve to an input scenario.
- **A scenario fails validation:** use `cuson --validate-only --scenario PATH` and correct the reported schema or dependency issue.

## Release checklist

1. Review the pull request and the complete CI run.
2. Build and inspect the wheel and Docker image from the merged commit.
3. Run the installed console command outside the source checkout.
4. Validate the bundled scenario catalog and a custom scenario.
5. Generate a report with metadata and verify the input hashes.
6. Retain the tested wheel/image, scenario inputs, and CI run reference.
7. Publish a Git tag and release only after an owner approves the release.
