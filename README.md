# TURN allocate

## Current version authority

Current development version: `0.1.0`. The services remain before the unreleased
0.24.0 milestone. Earlier 0.24/1.0 preparation and publication notes below are
historical and do not authorize those versions. Existing tags and historical
artifacts remain untouched. Development uses exact source pins and rebuilt
artifacts; no prior release is required. Version changes, tags and publication
require the owner's explicit authorization to the agent.

TURN allocate mints time-limited relay credentials for client applications.
It provides `POST /api/v1/turn/allocate` and `GET /api/v1/health/`.
The service does not deploy or operate coturn.

See [the API contract](docs/turn-allocate-v0.md) for authentication, request and
response formats, relay configuration and credential expiry.

## Build and test

Requires Python 3.13 and uv 0.11.26:

```sh
bash scripts/check-artifacts.sh
```

The script builds a wheel and source distribution, verifies the wheel's import
layout and runtime files, and runs seven credential/configuration tests against
both the installed wheel and a wheel rebuilt from the source distribution.
Tests run outside the checkout with fixture secrets and make no service calls.

GitHub Actions runs these checks for pull requests, pushes to `main`, and manual
runs. It uses disposable Ubuntu workers, read-only repository access and no
service or deployment credentials. Build dependencies are locked in `tooling/uv.lock`.

## Service integration

The artifact checks install the wheel without service dependencies. They verify
packaging and credential helpers, not application startup or HTTP/auth/event
integration. The latter tests are in `integration/tests/` and require the six
private shared libraries declared in `pyproject.toml`.

The service now has a frozen standalone 0.24 dependency graph. Full Git revisions
are embedded in package metadata; private packages are never resolved from public
PyPI. `bash scripts/check-package.sh --fixtures` runs all 24 retained credential,
HTTP/auth and event tests from source, an external wheel and a rebuilt sdist using
verified artifacts from the pinned dependency owners. Container configuration,
real database/provider integration and coturn operation remain separate work.

## Release channels

Main validation retains its exact qualified files in Actions artifacts. It does
not create GitHub releases or tags. Historical `test-<commit>` prereleases remain
qualification evidence and do not establish an accepted stable release.

Stable publication requires an explicit `vMAJOR.MINOR.PATCH` tag, the exact
successful main validation artifact, compatible declared contracts and either an actual
immutable stable baseline or the explicit verified initial-release path. The publisher independently verifies that evidence;
successful caller jobs alone cannot establish acceptance. Missing evidence fails closed. Package qualification, coordinated consumer
acceptance and runtime deployment remain separate.

### Package preparation

`bash scripts/check-package.sh --fixtures` runs the existing source, fresh-wheel
and rebuilt-source-archive consumers without private Git credentials. Fixtures
come from previously qualified immutable owner artifacts at the exact revisions
pinned by this package; the manifest records their digests and source provenance. The verifier checks
root metadata, the complete active lock graph and transitive wheel metadata.
Explicit private extras and unrecognized conditional pins fail closed.

The read-only pull-request workflow retains tested wheels, source archives and
an artifact-derived runtime inventory as Actions artifacts. It does not publish
releases. These are preparation evidence, not an accepted synchronized dependency
baseline: the package and active dependencies are prepared as 0.24, while comparison against
a qualified prior owner baseline remains separate work. Existing owner test boundaries
and live/provider qualification requirements continue to apply.

## Test qualification and stable acceptance

GitHub `test-<commit>` prereleases are development snapshots. Their embedded
package version does not reserve a stable version. Artifact and consumer evidence
belongs under `releases/qualification`. Owning-package and artifact validation
remain separate from stable release admission. Future test receipts must carry
an explicit non-stable classification.

`releases/accepted` and `SPANOPTICON_RELEASE_BASELINE_SHA` are reserved for an
actual immutable stable GitHub release. The pinned shared guard verifies the live
release channel, stable tag source and asset digests; a test snapshot cannot
become accepted through a provenance label. No stable baseline is recorded until
that release exists. Stable publication remains closed without a valid baseline;
first stable bootstrap and coordinated release qualification remain separate.
No stable version, approval prerequisite or deployment is introduced here.


### Initial stable declaration

When there is no accepted stable release, the pinned admission workflow checks
this repository's complete live release inventory and the exact owning package
versions against `releases/candidate`. A stable release or incomplete inventory
rejects this path. Candidate metadata identifies built artifacts; it does not
establish an accepted baseline or publish anything. The exact-pinned publisher
independently validates tested bytes and serializes any later explicit first
stable publication. Test snapshots remain qualification evidence only.
