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

Successful main-push validation retains the validated Python wheel and source distribution and publishes
an immutable `test-<commit>` GitHub prerelease. Push a `vMAJOR.MINOR.PATCH`
tag at that tested commit to promote the exact files to a stable release,
without rebuilding. Repository visibility applies to all package assets.
Package metadata versions are preserved; these are GitHub distribution snapshots,
not automatic PyPI publication or service deployment.

Promotion requires the original Actions artifact (90-day requested retention;
organization policy may shorten it). Expired evidence fails closed: validate a
new main revision. The publisher verifies the run, source, workflow and artifact
digest independently of release metadata. Repository immutable releases must be
enabled. See the [shared release contract](https://github.com/hyperme-sh/.github/blob/7749591fccd30d46ba9b0adabe82114001c9d0de/actions/release-channel/README.md).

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
