# CUSON authenticated investigation API

CUSON 1.2.0 adds an optional FastAPI service backed by PostgreSQL. The original offline Python CLI and C++ reference executable remain available. Install API dependencies with `python -m pip install ".[api]"`.

The API is a single-tenant service: users in one deployment work in the same case register. It does not provide organization-level tenant isolation.

For integration testing, install `python -m pip install ".[api,test]"`, configure `CUSON_DATABASE_URL` and `CUSON_JWT_SECRET` to point at a disposable PostgreSQL database, run `alembic upgrade head`, and execute `python -m unittest discover -s tests -v`. The API tests delete and recreate fixture rows in their tables; never target a production database.

## Authentication

The API uses OAuth2 password-form sign-in and short-lived signed bearer access tokens. Passwords are hashed with Argon2 before persistence. The JWT signing key is read from `CUSON_JWT_SECRET`, must be at least 32 characters, and should be generated from a cryptographically secure random source. The initial bootstrap password is supplied only to the one-off Compose bootstrap profile, not the long-running API service.

- Token endpoint: `POST /api/v1/auth/token`
- Current identity: `GET /api/v1/auth/me`
- Sign out: `POST /api/v1/auth/logout`
- Change password: `POST /api/v1/auth/change-password`

Sign in with form-encoded credentials:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/auth/token \
  -H "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "username=case.investigator" \
  --data-urlencode "password=YOUR_PASSWORD"
```

Use the returned `access_token` on subsequent requests:

```bash
curl http://127.0.0.1:8000/api/v1/auth/me \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN"
```

Access tokens expire after 20 minutes by default. The configured range is 5-60 minutes. There are no refresh tokens. Logging out, changing a password, resetting a password, changing a user's role, or disabling a user increments that user's token version and invalidates their existing access tokens.

Sign-in attempts are throttled per HMAC-derived username/client-address key. The default is eight failures per 15-minute window. The database stores the keyed hash rather than the submitted username or source address in the throttle table. Configure the window and threshold with `CUSON_LOGIN_WINDOW_SECONDS` and `CUSON_LOGIN_MAX_ATTEMPTS`.

There is no public self-registration route. Administrators create and manage user accounts. Password recovery is an administrator-assisted reset.

## Roles and permissions

| Capability | Admin | Investigator | Analyst | Viewer |
|---|---:|---:|---:|---:|
| List and manage named users | Yes | No | No | No |
| Create cases | Yes | Yes | No | No |
| Read cases | All | Created or assigned | All | All |
| Update case details/status | All | Created or assigned | No | No |
| Assign a case to an investigator | Yes | No | No | No |
| Add case notes | Yes | Yes, scoped cases | No | No |
| Attach simulation/analysis results | Yes | Yes, scoped cases | Yes | No |
| Read notes and analyses | All | Scoped cases | All | All |
| Read case audit history | All | Scoped cases | No | No |
| Read global audit events | Yes | No | No | No |

Role checks are enforced in API dependencies and object-level case scope checks. Hiding a button in a client does not grant or restrict access.

Investigators see cases they created or that an administrator assigned to them. Analysts and viewers can read the single-tenant case register but cannot change case metadata. Analysts can append analysis results. Viewers are read-only.

## Initial administrator

Run migrations before the bootstrap command. Set these environment variables for the one-time command:

- `CUSON_BOOTSTRAP_ADMIN_USERNAME`
- `CUSON_BOOTSTRAP_ADMIN_DISPLAY_NAME`
- `CUSON_BOOTSTRAP_ADMIN_PASSWORD`

The password must be 12-128 characters and must not contain control characters or leading/trailing whitespace. The bootstrap command creates an administrator only when the database contains no users. It refuses to run against a populated user table.

```bash
python -m cuson.api.bootstrap_admin
```

Do not put the bootstrap password in source control or a production image. Remove the one-time bootstrap password from the deployment environment after creating the first administrator.

## Investigation cases

A case has a generated CUSON case number, title, description, category, priority, status, creator, optional investigator assignee, version, and timestamps.

- Statuses: `open`, `in_progress`, `under_review`, `closed`, `archived`.
- Priorities: `low`, `normal`, `high`, `critical`.
- Categories: `infrastructure`, `service_disruption`, `dependency_failure`, `planning_review`, `other`.

Supported status transitions are:

- `open` → `in_progress` or `closed`
- `in_progress` → `under_review` or `closed`
- `under_review` → `in_progress` or `closed`
- `closed` → `archived`
- `archived` → no further transition

Case update and assignment operations require `expected_version`. The server increments the version after a successful update and returns HTTP 409 when another update has already changed the record. Clients should reload the case and retry against the latest version.

Create a case:

```bash
curl -X POST http://127.0.0.1:8000/api/v1/cases \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Regional power resilience review",
    "description": "Review modeled downstream effects from a power disruption.",
    "category": "service_disruption",
    "priority": "high"
  }'
```

List and filter cases:

```text
GET /api/v1/cases?page=1&page_size=25&status=open&priority=high&q=power
```

Other case endpoints:

| Method | Route | Purpose |
|---|---|---|
| GET | `/api/v1/cases/{case_id}` | Read a case |
| PATCH | `/api/v1/cases/{case_id}` | Update case fields/status with expected_version |
| PATCH | `/api/v1/cases/{case_id}/assignment` | Administrator assignment with expected_version |
| GET/POST | `/api/v1/cases/{case_id}/notes` | Read or append a case note |
| GET/POST | `/api/v1/cases/{case_id}/analyses` | Read or append a stored scenario analysis |
| GET | `/api/v1/cases/{case_id}/audit` | Read case audit history |

There are deliberately no case-delete, note-edit, note-delete, or analysis-edit API routes. Corrections should be added as new notes or analyses so the investigation record retains its earlier entries. This is enforced at the application API boundary; database administrators still have the technical ability to change database contents.

## Stored scenario analyses

Analysts, investigators with case access, and administrators can attach one of four deterministic analysis types to a case:

- `simulation`
- `outage`
- `recovery`
- `comparison`

The API validates the scenario payload with the same CUSON domain model and invokes the existing simulation engine. It stores the original baseline scenario, optional candidate scenario, analysis type, resulting report, author, and creation time. Each input scenario is limited to 1 MiB. The API request body is limited by the configured request-size middleware.

For comparison mode, supply both `baseline_scenario` and `candidate_scenario`. For other modes, omit `candidate_scenario`. For recovery mode, `crews` is between 1 and 20.

The stored inputs and outputs are a reproducibility record, not proof that the scenario accurately represents a real city.

## Audit history

The API records successful sign-ins, password changes, logouts, user creation/updates/password resets, case creation/updates/assignment, note additions, and analysis additions. Audit details avoid storing passwords, bearer tokens, or full note contents.

- `GET /api/v1/audit` is administrator-only and supports exact `action` and `object_type` filters.
- `GET /api/v1/cases/{case_id}/audit` is available to administrators and investigators who can access the case.

Audit records and investigation notes have no mutation routes. Keep database access and backups restricted.

## API discovery and health

- Interactive API documentation: `/api/docs`
- OpenAPI schema: `/api/openapi.json`
- Liveness: `/health/live`
- Readiness (includes a database connectivity check): `/health/ready`

Health endpoints do not expose database credentials or connection details.

## Common status codes

| Code | Meaning |
|---|---|
| 200 | Request succeeded |
| 201 | Case, user, note, or analysis created |
| 204 | Password/logout action succeeded |
| 401 | Missing, invalid, expired, or revoked access token |
| 403 | Authenticated user lacks the required role/permission |
| 404 | Resource not found or outside investigator case scope |
| 409 | Duplicate username, last-admin protection, or stale case version |
| 413 | Request or scenario snapshot too large |
| 422 | Invalid request, role value, case transition, or scenario |

## Operational boundary

This release is a single-tenant case-management API around the existing offline CUSON analysis engine. It does not ingest live city sensors, dispatch field teams, control infrastructure, provide evidence-chain certification, or implement multi-tenant isolation. Deploy behind HTTPS, restrict network access, back up PostgreSQL, and review role assignments before storing sensitive investigation data.
