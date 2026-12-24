# Security policy

## Scope

BRAIN is a local-first prototype for coarse, non-personal operational observation review. The supported deployment is a single trusted local operator on loopback. The project does not provide authentication, authorisation, TLS, multi-user isolation, or tamper-evident audit identity.

## Reporting a vulnerability

Please do not disclose suspected vulnerabilities in a public issue. Use GitHub's private vulnerability reporting or contact the repository owner through a private channel. Include the affected commit, reproduction steps, impact, and any safe proof of concept. Do not include real personal data, classified material, credentials, or sensitive operational information.

## Deployment requirements

- Keep the default bind address at 127.0.0.1.
- Do not expose the service or Docker port to an untrusted network.
- Do not enter personal identifiers, biometrics, precise coordinates, classified information, or sensitive source material.
- Restrict filesystem permissions on the SQLite database and its containing directory.
- Back up and retain local data according to the organisation's approved policy.
- Before any multi-user or operational deployment, add approved authentication, authorisation, TLS, managed secrets, audit controls, retention/deletion processes, monitoring, and an independent security review.

## Built-in safeguards

- Request bodies are capped at 16 KB and require JSON content types.
- Domain inputs are strictly validated and unexpected fields are rejected.
- SQL operations use bound parameters.
- Static asset routes are allow-listed.
- User-entered data is rendered with browser text nodes rather than HTML interpolation.
- Browser security headers restrict framing, content sources, and device permissions.
- The default server binds to the loopback interface.
- The container runs as a non-root user and Compose publishes only to host loopback.

These safeguards reduce common risks but do not make the prototype appropriate for internet-facing or classified use.
