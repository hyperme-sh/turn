# TURN allocate

TURN allocate mints time-limited relay credentials for the client-mesh services
plane. It is separate from Hypermesh rentals and does not deploy coturn.
The API is `POST /api/v1/turn/allocate`; health is `GET /api/v1/health/`.
See [the retained service contract](docs/turn-allocate-v0.md).

## Phase C artifact checks

Requires Python 3.13 and uv 0.11.26:

```sh
bash scripts/check-artifacts.sh
```

This builds a wheel and source distribution using a separately locked tooling
environment. The wheel now installs `turn_service/` at the import root instead of
`src/turn_service/`. The source distribution includes tests, docs and provenance.
Archive checks compare every runtime Python file to the source bytes. Seven pure
credential/configuration cases run outside the checkout against the installed
wheel, then again against a wheel rebuilt from the sdist. These cases retain the
original source assertions, including TTL, relay-host refusal and HMAC output.
Only test fixture secrets are used; the checks make no service or payment calls.

These are **artifact checks, not standalone service acceptance**. The deliberately
separate `tooling/uv.lock` locks only the artifact-test tools. `--no-deps` installs
are limited to the pure credential checks; they do not prove app startup.

## Remaining service extraction

The six declared shared dependencies still require coordinated library extraction,
immutable pins and a service lock: controlplane-api, tenancy, identity, core, db,
and events. The existing workspace source markers remain explicit unresolved
integration requirements; `uv sync` at the root is not a supported standalone
service setup yet. Do not resolve these private dependencies from public PyPI.

The full original HTTP/auth/event tests and fixtures remain unchanged under
`integration/tests/`. They require the shared-library/legacy compatibility packages
and are not collected by artifact checks. `integration/Dockerfile.monorepo` retains
the original container build for provenance; it still needs the source monorepo.
A destination Dockerfile, frozen service dependency closure, full HTTP/event tests,
app startup and deployment checks must pass before adoption.

## Provenance and CI

Source history is retained from Panopticon revision
`2d92d13f38d491c298631b9b9296979c1fbadd19`. `EXTRACTION.json` is the original
import receipt; `SOURCE-MANIFEST.json` records file relocation and unchanged bytes.
Runtime behavior and package version 0.1.0 are unchanged. Historical source guidance
is in `docs/source-README.md` and `docs/source-AGENTS.md`.

The prepared artifact workflow uses isolated GitHub-hosted workers, existing
allowed action pins, read-only contents and no credentials. Actions remain disabled
pending destination policy review. No source deletion, service cutover, runtime
migration or Phase B financial change is performed by this PR.
