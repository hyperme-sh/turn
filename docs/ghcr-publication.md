# GHCR publication preparation

`.github/workflows/ghcr-test.yml` publishes qualified merged-main builds to immutable
`ghcr.io/hyperme-sh/turn/runtime:sha-<revision>` tags and, when the commit is still the tip
of `main`, updates the moving `ghcr.io/hyperme-sh/turn/runtime:latest` channel. It has no PR,
tag, release or manual publication trigger. Repository and package visibility are unchanged.
The broader release template remains inactive; stable publication is not enabled.

The main workflow qualifies source, internal package builds and the final container on
GitHub-hosted Ubuntu before registry login. The container check can retain its image through
an explicit output-file option only after every check passes. Ordinary preparation still
removes its image on success or failure. The publisher verifies the retained image ID and OCI
source revision, runs immutable-tag preflight checks before any `:latest` mutation, tags and
pushes that same image without rebuilding, then pulls registry tags without running them and
compares the qualified image ID. Registry digests are diagnostic records, not deployment pins.

Historical qualification manifests may record `channel: "test"`; current runs record
`channel: "main"`. Neither channel publishes a `:test` image tag.

The inactive release template retains the existing automated 0.1 release admission and uses
only the owner-authorized version tag. It neither creates a Git tag/release nor moves
`:latest`. Stable release activation and each stable release/promotion still require the
owner's specific authorization; no version is selected or advanced here.

Registry login uses the job token and an owned temporary Docker config, removed on exit. Only
the main publication job requests package write permission. PR preparation remains read-only.
Persistent runners do not isolate jobs from one another: contributor/fork access and
shared-runner trust must be checked at activation and reassessed when access changes. Delayed
login and cleanup are not cross-job security boundaries.

## Remaining operations

- Inspect the package's repository linkage, writer roles, unrelated Actions access and legacy
  publishing tokens before activation. GHCR permissions apply to repositories/roles, not
  individual workflow files; writer confinement also depends on limiting workflow-token
  permissions and reviewing workflow changes.
- Preserve owner administrative access. Package visibility is separate from repository
  visibility. Neither is changed here; no anonymous-pull readiness is claimed.
- Activate stable publication only in a separately authorized change. Qualification and
  publication do not establish deployed integration readiness.

The source/replacement materials stay inside the image. There are no Actions package/snapshot
distribution archives. Deployed integration/e2e remains in the scheduled Infra nightly lane;
this tooling does not call shared TEST environments.