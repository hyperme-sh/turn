# TURN development

Read README.md and docs/turn-allocate-v0.md. Runtime code is in src/turn_service.
Preserve credential bytes, TTL/refusal behavior, tenant/auth scope and typed event
contracts when changing packaging or build tooling.

Run bash scripts/check-artifacts.sh for wheel layout and credential tests. The
separate tooling lock and --no-deps tests do not verify app startup. Full HTTP,
auth and event tests live in integration/tests and require the private shared
libraries. Never resolve those dependencies from public PyPI.

CI uses ubuntu-24.04, exact action SHAs, read-only contents and no deployment
credentials. Keep internal migration planning and receipts in hypermesh-docs;
repository documentation should describe the service and its development workflow.
