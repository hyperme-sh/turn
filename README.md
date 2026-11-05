# TURN allocate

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

A frozen service lock and standalone container configuration are not yet available.
The workspace source markers intentionally prevent an unsupported root `uv sync`.
Do not resolve these private service packages from public PyPI. Deployments require
the full integration suite and an application startup check.

## Release channels

Main validation retains its exact qualified files in Actions artifacts. It does
not create GitHub releases or tags. Historical `test-<commit>` prereleases remain
qualification evidence and do not establish an accepted stable release.

Stable publication requires an explicit `vMAJOR.MINOR.PATCH` tag, the exact
successful main validation artifact, compatible declared contracts and an actual
immutable stable baseline. The publisher independently verifies that evidence;
successful caller jobs alone cannot establish acceptance. Missing evidence and
first-stable bootstrap remain closed. Package qualification, coordinated consumer
acceptance and runtime deployment remain separate.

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

### Actions qualification and stable publication

Main merges and workflow completion do not publish GitHub test releases. Exact
qualification files remain in Actions artifacts with finite retention. The pinned
publisher independently verifies a real immutable stable baseline and refuses
qualification snapshots, even if a caller job reports success. Existing valid
stable records are retained; no release, version change, deployment or human
approval prerequisite is introduced by this correction.
