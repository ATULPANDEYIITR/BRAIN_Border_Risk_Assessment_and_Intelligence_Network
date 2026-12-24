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
- [x] CI runs tests and compile checks on supported Python versions.
- [x] README, CHANGELOG, SECURITY, .env.example, .gitignore, and deployment guidance are complete.
- [ ] A fresh checkout can be installed/run using only documented steps; verify through CI and documented commands.
- [x] No secrets, personal data, precise tracking, biometric identification, or tactical targeting capabilities are introduced.

## Prioritized milestones

1. **Preserve and baseline** — record the starting commit, inspect source/configuration/history, and retain a backup reference.
2. **Core domain and persistence** — define validated observation schema, transparent risk scoring, SQLite repository, and synthetic demo fixtures.
3. **Application and UX** — deliver local HTTP/JSON API and a polished responsive dashboard with accessible interaction patterns.
4. **Quality and hardening** — exercise domain, database, and HTTP integration paths; add input bounds, safe output handling, and security headers.
5. **Delivery** — add reproducible CI/container configuration and operational documentation; verify remote checks and record any environment limitations.

## Explicit operating assumptions

- The application starts on 127.0.0.1 and uses a local SQLite file by default.
- The prototype handles only coarse sector labels and non-identifying summaries. Users must not enter names, identifiers, precise coordinates, or sensitive source material.
- Risk scores are transparent prioritization heuristics and require qualified human review. They must not be used for enforcement, targeting, or decisions about individuals.
- No external data provider, paid service, cloud account, or deployment credential is assumed.
