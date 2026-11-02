# TURN extraction context

Read README.md and docs/turn-allocate-v0.md. Runtime is src/turn_service.
Keep credential bytes, TTL/refusal behavior, tenant/auth and typed event contracts
unchanged during mechanical extraction. SOURCE-MANIFEST.json records provenance.

Run bash scripts/check-artifacts.sh for archive layout and pure credential cases.
The tooling lock does not establish service dependency closure. Never describe
--no-deps artifact tests as successful app startup or HTTP integration. The original
service tests and monorepo Dockerfile remain under integration/ until shared
libraries, immutable pins and a frozen service lock are ready.

Private service package names must not be resolved from public PyPI. Keep workspace
markers explicit until the reviewed private dependency pins replace them. Actions
stay disabled until Infra's isolation policy review; use ubuntu-24.04, exact action
pins and no deployment credentials for artifact checks.
