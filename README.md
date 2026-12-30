# BRAIN — Border Risk Assessment and Intelligence Network

BRAIN is a local-first, human-supervised workspace for recording, reviewing, and prioritising **aggregated, non-personal operational observations**. It combines a responsive dashboard, a small JSON API, and SQLite persistence in a dependency-free Python application.

> **Important:** BRAIN is a prototype decision-support tool. Its triage indicator is a transparent heuristic, not a validated prediction, intelligence assessment, probability, or substitute for qualified human judgement. It must not be used to identify, track, target, or make enforcement decisions about individuals.

## Product capabilities

- **Situation overview:** active queue, review workload, average triage indicator, priority bands, and category mix.
- **Observation register:** coarse sector labels, operational category, occurrence time, severity, exposure, analyst confidence, and a short non-identifying note.
- **Human review workflow:** move an observation from Open to In review to Closed.
- **Explainable scoring:** a deterministic 0–100 heuristic with visible factor weights and score bands.
- **Local persistence:** SQLite database stored on the host; synthetic sample scenarios are clearly marked.
- **Responsive interface:** keyboard-visible focus, semantic tables and forms, status announcements, reduced-motion support, and mobile layouts.
- **Privacy-oriented defaults:** loopback binding, no external data feeds, no third-party front-end assets, bounded request bodies, and restrictive browser security headers.

## Requirements

- Python 3.11 or newer.
- No third-party Python packages are required.
- Optional: Docker Engine and Docker Compose for containerised local use.

## Quick start

From the repository root:

~~~bash
python --version
python main.py
~~~

Open http://127.0.0.1:8000 in a browser. The first run creates the local data directory and SQLite database. By default, an empty database receives six clearly labelled synthetic demo scenarios so the dashboard is useful immediately.

To start with an empty database:

~~~bash
python main.py --no-demo-data
~~~

To use a different database path or port:

~~~bash
python main.py --db ./private-data/brain.sqlite3 --port 8100
~~~

Press Ctrl+C to stop the server. The database remains on disk.

## Configuration

Configuration is read from environment variables. The application does not automatically load a .env file; set the variables in your shell or deployment environment.

| Variable | Default | Purpose |
|---|---|---|
| BRAIN_HOST | 127.0.0.1 | Bind address. Keep loopback for local use. |
| BRAIN_PORT | 8000 | HTTP port, from 1 to 65535. |
| BRAIN_DB_PATH | data/brain.sqlite3 | SQLite database path. |
| BRAIN_SEED_DEMO | true | Add synthetic records only when the database is empty. |

The .env.example file lists the supported values. The --host, --port, and --db command-line options override the corresponding environment defaults. The --no-demo-data option suppresses demo seeding for that startup.

## Dashboard guide

**Priority bands** group active observations by their current triage score. **Observation categories** show the mix of infrastructure, environment, mobility, logistics, public safety, and other records. The register supports client-side search and status/category filters. The Review action moves an open record to In review; Close completes a reviewed item.

The New observation form requires a broad sector label, category, occurrence time, severity, exposure, and analyst confidence. Source label and note are optional. Use descriptive labels such as “Northern sector”, not addresses or coordinates. Do not enter names, personal identifiers, biometric material, precise locations, sensitive source material, or information about a person's identity or intent.

Synthetic demo observations are marked in the register and tagged with the source label “Synthetic demo”. They are illustrative fixtures, not real incidents or intelligence.

## Triage indicator

The displayed score is recalculated from four explicit components:

| Component | Weight | Input |
|---|---:|---|
| Severity | 40% | Analyst-entered scale from 1 to 5 |
| Exposure | 30% | Analyst-entered scale from 1 to 5 |
| Confidence | 20% | Analyst-entered confidence from 0 to 1 |
| Freshness | 10% | Linear decay from 1 to 0 over 30 days |

Each component is normalised to its stated weight. The sum is rounded to an integer from 0 to 100. Bands are Low (below 35), Moderate (35–59), High (60–79), and Critical (80–100). Scores are prioritisation cues only; their weights have not been calibrated against outcome data and must not be interpreted as likelihoods or forecasts.

## JSON API

All API routes are local to the same origin and use JSON. The health route performs a read-only readiness check against the configured SQLite file; it does not create a missing database. A healthy response includes `database: ok` and `schema_version: 2`. An unavailable or incompatible database returns HTTP 503 with a generic degraded status.

| Method | Endpoint | Description |
|---|---|---|
| GET | /api/v1/health | Service health, application version, database readiness, and schema version. Returns HTTP 503 when the configured SQLite database is unavailable or incompatible. |
| GET | /api/v1/summary | Aggregate queue and risk-band counts. |
| GET | /api/v1/observations | Recent observations, maximum 100. |
| POST | /api/v1/observations | Validate and create a non-personal observation. |
| PATCH | /api/v1/observations/{id}/status | Change a record to open, review, or closed. |

Observation listing accepts optional limit (1–100), status, and category query parameters. Example:

~~~bash
curl http://127.0.0.1:8000/api/v1/summary
~~~

Create an observation:

~~~bash
curl -X POST http://127.0.0.1:8000/api/v1/observations \
  -H "Content-Type: application/json" \
  -d '{
    "sector": "West sector",
    "category": "logistics",
    "severity": 3,
    "confidence": 0.75,
    "exposure": 2,
    "description": "Illustrative capacity constraint."
  }'
~~~

The API rejects unknown fields, invalid categories/statuses, naive or future timestamps, coordinates in text fields, invalid score inputs, non-JSON payloads, and request bodies larger than 16 KB. Database queries are parameterised. No CORS access is enabled.

## Advanced analytics and review integrity

Phase 2 adds analytical views that summarise the observation register without introducing individual-level profiling or geospatial targeting.

### Activity trends
The activity chart supports 7, 30, and 90 day windows. It groups records by UTC occurrence date and reports daily recorded totals, current active/closed counts, and average current triage score. Empty days are included for a continuous timeline. This is descriptive history, not a forecast.

### Data-quality review prompts
- Active records older than 30 days.
- Active records with analyst confidence below 0.50.
- Active records without a non-identifying source label.
- Possible duplicate groups based on the same coarse sector, category, and UTC occurrence day.

Possible duplicates are review candidates, not confirmed duplicates. Distinct reports can legitimately occur in the same sector on the same day.

### Application event history
Record creation, synthetic demo seeding, and status transitions append an event to the SQLite audit table in the same transaction as the corresponding record change. Audit events contain record ID, coarse sector/category, event time, status transition, and a fixed actor label. Raw observation descriptions are not copied into audit events. SQLite triggers reject ordinary UPDATE/DELETE statements against audit rows.

**Audit limitation:** this is an application-level history aid, not a tamper-proof audit system. Operator identities are not authenticated; the actor value is explicitly unattributed. A person with database ownership can modify the database or remove its triggers. Do not treat this history as a compliance record or evidence chain.

### Advanced API endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | /api/v1/analytics/trends?days=30 | Daily aggregate trend for 7–90 days. |
| GET | /api/v1/analytics/quality | Data-quality review prompts for active records. |
| GET | /api/v1/audit?limit=25 | Recent application events, maximum 100. |

The health endpoint reports database schema version 2. Existing SQLite data is preserved; schema updates add audit tables and indexes without replacing observation records.

## Architecture

~~~text
.
├── main.py
├── src/
│   └── brain/
│       ├── domain.py          # validation and risk indicator
│       ├── repository.py      # SQLite schema, fixtures, and queries
│       ├── server.py          # HTTP server and versioned JSON API
│       └── web/
│           ├── index.html
│           ├── app.css
│           └── app.js
├── tests/
│   ├── test_domain.py
│   ├── test_repository.py
│   ├── test_server.py
│   └── test_main.py
├── .github/workflows/ci.yml
├── Dockerfile
└── compose.yaml
~~~

The domain layer validates inputs and computes the triage indicator. The repository layer owns SQLite persistence. The server layer exposes static assets and the API using Python's standard library. The browser client renders API data using text nodes rather than interpolating user-entered content as HTML.

## Tests

Run the full test suite from the repository root:

~~~bash
python -m unittest discover -s tests -v
python -m compileall -q main.py src tests
~~~

The tests cover validation boundaries, score calculations, demo seeding, persistence and status transitions, HTTP integration, security headers, invalid content types, oversized bodies, missing records, and the CLI help path. GitHub Actions runs the suite on Python 3.11, 3.12, and 3.13.

## Local container deployment

Build and start the container:

~~~bash
docker compose up --build -d
docker compose logs -f
~~~

The Compose configuration publishes the service on 127.0.0.1:8000 and stores SQLite data in a named volume. Stop the container with:

~~~bash
docker compose down
~~~

The named data volume is retained by the normal down command. Do not use volume-removal options unless you intentionally want to erase the local database.

## Security and deployment boundaries

The default application is intended for a single trusted local operator. It has **no user authentication, authorisation, TLS termination, multi-user isolation, or audit identity**. The HTTP server is a lightweight standard-library implementation, not a hardened internet-facing service. The container binds internally to all interfaces only so the Compose loopback port mapping can work; the published host port remains loopback-only.

Do not bind to a public interface, publish the container port publicly, or place the app on an untrusted network. A real operational deployment requires an approved identity provider, role-based access control, TLS, managed secrets, tamper-evident audit logging, retention controls, security review, and an authorised infrastructure environment. None is provisioned by this repository. Do not upload classified, restricted, personal, or otherwise sensitive information.

See SECURITY.md for the security reporting and handling policy.

## Troubleshooting

- **Port already in use:** start with --port 8100 or set BRAIN_PORT.
- **Database cannot be opened:** check that the selected directory exists and is writable by the application user.
- **Dashboard does not load:** verify that the server is still running and that the browser is using the URL printed by main.py.
- **No sample data appears:** demo data is inserted only into an empty database. Existing databases are never overwritten.
- **Container is unhealthy:** inspect docker compose logs and confirm that the named volume is writable.
- **A request is rejected:** check required fields, valid category/status values, timezone-aware ISO 8601 times, the 16 KB request limit, and the prohibition on precise coordinates.

## Licence

No licence has been added or changed by this delivery. All rights remain subject to the repository's existing terms and owner decisions.
