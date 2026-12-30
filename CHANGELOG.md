# Changelog

## 2026-12-30

### Added
- Read-only SQLite readiness checks that verify the expected schema and required application tables without creating or mutating a database.
- A degraded HTTP 503 health response when the configured database is missing, corrupt, or schema-incompatible.
- A live dashboard service indicator with accessible status announcements and a 30-second readiness refresh.

### Tests
- Added database health tests for healthy, missing, incompatible, corrupt, and unsupported in-memory database states.
- Extended HTTP and dashboard integration coverage for degraded readiness and live health status.

# Changelog

All notable project changes are documented here.

## [1.1.0] - 2026-12-24

### Added
- UTC daily activity analytics with 7, 30, and 90 day windows.
- Data-quality review prompts for stale, low-confidence, missing-source, and possible-duplicate records.
- Transactional append-only application events for seeded, created, and changed-status observations.
- Dashboard trend visualisation, review-integrity panel, and recent activity feed.
- Schema version 2 with additive audit tables, indexes, and update/delete guard triggers.
- Additional repository and HTTP integration coverage.

### Security and interpretation
- Audit actor attribution is explicitly marked unauthenticated and must not be treated as a tamper-proof or compliance audit log.
- Duplicate candidates are review prompts, not proof that two observations are the same event.
- Trend counts are descriptive history, not forecasts or incident probabilities.

## [1.0.0] - 2026-12-24

### Added
- Local-first BRAIN dashboard with responsive overview and observation register.
- SQLite persistence and clearly identified synthetic demo scenarios.
- Versioned JSON health, summary, list, create, and status-update endpoints.
- Validated observation schema and transparent four-factor triage indicator.
- Human review workflow with open, review, and closed states.
- Security headers, bounded JSON requests, parameterised database queries, and loopback-first defaults.
- Unit and HTTP integration tests.
- GitHub Actions CI, non-root Docker image, and loopback-only Compose deployment.
- Product, architecture, setup, security, and troubleshooting documentation.

### Security and scope
- Excludes personal identification, biometric processing, precise coordinates, individual tracking, and automated enforcement decisions.
- No third-party runtime dependencies or external data feeds.
- Documents the prototype's lack of authentication and production-network controls.
