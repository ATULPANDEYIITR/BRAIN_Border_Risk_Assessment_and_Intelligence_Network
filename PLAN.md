# BRAIN delivery plan

## Product scope

BRAIN (Border Risk Assessment and Intelligence Network) is a local-first, human-supervised decision-support prototype for recording and reviewing **aggregated, non-personal operational observations**. It provides transparent triage indicators and a compact situational dashboard. It is not a predictive threat model, an identity system, a surveillance platform, or an automated decision-maker.

## Definition of done

- [x] A documented local application starts from the repository root with Python's standard library only.
- [x] A responsive, accessible dashboard presents summary indicators, an observation register, filters, and a safe observation-entry workflow.
- [x] A versioned JSON API exposes health, summary, observation listing/creation, and status review.
- [x] Input validation, bounded request sizes, safe SQL parameterization, security headers, and local-only defaults are implemented.
- [x] SQLite persistence is initialized safely; synthetic demo records are clearly identified and never mixed with user-submitted data as real events.
- [x] Risk indicators are deterministic, explainable, and explicitly labelled as triage aids rather than predictions.
- [x] Automated unit, repository, and HTTP integration tests cover normal and invalid paths.
- [x] CI runs tests and compile checks on Python 3.11, 3.12, and 3.13.
- [x] README, CHANGELOG, SECURITY, .env.example, .gitignore, and deployment guidance are complete.
- [x] A fresh GitHub-hosted checkout can compile, test, run the CLI smoke check, build the container, start the service, and verify the HTTP health/dashboard routes.
- [x] No secrets, personal data, precise tracking, biometric identification, or tactical targeting capabilities are introduced.

## Prioritized milestones

1. **Preserve and baseline** — completed. The original commit is retained on branch backup-before-agent.
2. **Core domain and persistence** — completed. Validated observation schema, transparent triage score, SQLite repository, and synthetic demo fixtures are implemented.
3. **Application and UX** — completed. Local HTTP/JSON API and responsive dashboard with accessible interactions are implemented.
4. **Quality and hardening** — completed for the local prototype. Unit, repository, and HTTP integration coverage passes; bounded inputs, safe output handling, parameterised SQL, and security headers are present.
5. **Delivery** — completed for repository and container CI. Operational documentation and Docker/Compose setup are committed; live hosting and tags remain unavailable because no deployment credentials or tag-writing action are exposed.

## Explicit operating assumptions

- The application starts on 127.0.0.1 and uses a local SQLite file by default.
- The prototype handles only coarse sector labels and non-identifying summaries. Users must not enter names, identifiers, precise coordinates, or sensitive source material.
- Risk scores are transparent prioritization heuristics and require qualified human review. They must not be used for enforcement, targeting, or decisions about individuals.
- No external data provider, paid service, cloud account, or deployment credential is assumed.
- The application is not internet-facing or production-hardened; authentication, role-based access, TLS, audit identity, retention policy, and independent security review are prerequisites for operational deployment.

## Phase 2 — advanced analytical capabilities

- [x] Preserve the phase-1 completion state on backup-phase-2-before-agent.
- [x] Add daily aggregate trend series with bounded 7–90 day windows.
- [x] Add data-quality review flags with reviewer guidance.
- [x] Add transactionally written application event history for create/status transitions.
- [x] Guard audit rows against application-level UPDATE and DELETE statements.
- [x] Add dashboard trend, quality, and activity views.
- [x] Add API, repository, and HTTP integration coverage for phase-2 features.
- [x] Document interpretation limits and unauthenticated audit attribution.
- [ ] Verify the phase-2 full CI matrix and container smoke test before declaring release complete.

