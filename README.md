# TURN allocate

TURN allocate mints time-limited relay credentials for client applications.
It serves `POST /api/v1/turn/allocate` and `GET /api/v1/health/`; it does not run
coturn. See [the API contract](docs/turn-allocate-v0.md) for authentication,
configuration, credential expiry and refusal behavior.

The development version is `0.1.1`. Product v0 is not a release version.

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
Relay deployment is separate. [Browser allocations](docs/features/browser-allocation.md) are stateless. Product keys are validated by Plane. TURN sends service allocation events
to the Events HTTP inbox and checks the committed event UUID before
returning the credentials.

The read-only preparation CI job runs `bash scripts/check-distribution.sh`:

- scan the exact committed source and every final-image layer for secrets;
- reject private files, hosted payment modules and embedded private deployment values;
- verify the locked Git dependency inventory and build it without credentials;
- print installed dependency licenses, notices and source references.

Temporary images and scan directories are removed after success or failure.
Nothing is uploaded or published. Preparation uses a GHCR-named local image;
there is no package/snapshot distribution or registry push.

[Preparation status](docs/public-preparation.md) records the Apache-2.0 owner
license, copied dependency notices and exact source/replacement materials.
Merged `main` publishes immutable `vX.Y.Z` tags and a moving `:latest`
channel when the commit is still the branch tip. Exact source hashes identify
what the checks built, not a deployment pin.

## Runtime distribution

Runtime builds do not download or bundle third-party source archives. Owner
LICENSE/NOTICE and dependency legal texts remain in the image. Source-bundle
records describe earlier builds only; no separate source container is introduced.

## Container image selection

Container builds and CI select images by version or channel tag. CI checks
Dockerfiles, Compose files, and workflow image declarations for digest selectors.
A resolved digest may be recorded as provenance.

## Automatic image publication

The [runtime publisher](.github/workflows/publish-azure-runtime-image.yml) uses
`azure/login` v3.1.1 with GitHub OIDC to authenticate to Azure after the
package and distribution checks pass.

Each push to `main` builds the runtime and allocates the next Git patch tag
on the major.minor line declared in `pyproject.toml`. Before creating the Git
tag, CI skips patches already in either registry, including versions left over
from a previous repository. Registry lookup errors stop the run.
CI publishes that version
to `ghcr.io/hyperme-sh/turn/runtime` and `acrfybereus2cg47.azurecr.io/turn`. Only the current main revision advances `latest`.
Retries keep existing versions. Missing versions and both current-main
`latest` aliases are written from this run's checked local build.
Registry write failures fail the run. Publication never depends on matching
image digests. Infra polls for TEST updates and manages production separately.

Package versions use `MAJOR.MINOR.PATCH`. A PR may change the major or minor.
Main allocates the next patch automatically.
