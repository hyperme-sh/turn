# TURN allocate

TURN allocate mints time-limited relay credentials for client applications.
It serves `POST /api/v1/turn/allocate` and `GET /api/v1/health/`; it does not run
coturn. See [the API contract](docs/turn-allocate-v0.md) for authentication,
configuration, credential expiry and refusal behavior.

The development version remains `0.1.0`. Product v0 is not a release version.

## Development checks

Python 3.13 and uv 0.11.26 are required. Existing offline unit and contract checks:

```sh
bash scripts/check-artifacts.sh
bash scripts/check-package.sh --fixtures
```

Wheels and source archives are temporary build inputs for those checks, not a
service distribution. Shared-library fixtures are checked against their exact
locked owner revisions. They are never substituted with public PyPI packages.
The retained HTTP/auth/event tests use mock dependencies and make no shared
service calls. Integration/e2e and shared TEST readiness belong to Infra's
scheduled `turn-installed` lane; do not start that batch manually.

## Container preparation

The Dockerfile builds the locked runtime without Git credentials and installs
TURN non-editably. Its final stage contains the runtime environment, runs as an
unprivileged user, and receives relay secrets only through deployment configuration.
It does not install or operate a relay. TURN explicitly retains its existing
PostgreSQL event publisher while adopting the public dependency graph; this
preparation does not change the event table, schema or delivery transport.

The read-only preparation CI job runs `bash scripts/check-distribution.sh`:

- scan the exact committed source and every final-image layer for secrets;
- reject private files, hosted payment modules and embedded private deployment values;
- verify the locked Git dependency inventory and build it without credentials;
- print installed dependency licenses, notices and source references.

Temporary images and scan directories are removed after success or failure.
Nothing is uploaded or published. Preparation uses a GHCR-named local image;
there is no package/snapshot distribution or registry push.

[Preparation status](docs/public-preparation.md) records the Apache-2.0 owner
license, copied dependency notices and exact source/replacement materials. The reachable-history review retains
explicit hosted-code findings that prevent public-source clearance. Successful checks do not authorize redistribution. Repository/image
publication is tracked separately in [Infra #993](https://github.com/FyberLabs/infra/issues/993).
TEST services use a moving channel and compatible independent patches; exact
source hashes identify what the checks built, not a deployment pin.

## Runtime distribution

Runtime builds do not download or bundle third-party source archives. Owner
LICENSE/NOTICE and dependency legal texts remain in the image. Source-bundle
records describe earlier builds only; no separate source container is introduced.

## Container image selection

Container builds and CI select images by version or channel tag. CI checks
Dockerfiles, Compose files, and workflow image declarations for digest selectors.
A resolved digest may be recorded as provenance.
