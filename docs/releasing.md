# Releasing turn

Releases for this service are container images, tagged with channel or version tags only. There is no Python package, wheel, or prepared-snapshot distribution.

- TEST uses the `:test` channel tag.
- Production uses a protected `vX.Y.Z` tag in Azure Container Registry. The production tag remains write-protected as described in [FyberLabs/infra#959](https://github.com/FyberLabs/infra/issues/959).

Public container publication and the remaining Apache repositories are tracked in [FyberLabs/infra#993](https://github.com/FyberLabs/infra/issues/993).

Pull-request and `main` checks still build and test the source, including any clean-source or secret scan already in those jobs, and then discard temporary distribution files. They do not retain or publish package artifacts.

The owner version policy also runs on tag pushes. The former package release-channel workflow has been removed.

To publish an authorized production version, use the **Publish the qualified
runtime version to Azure** workflow from `main`. Supply the existing
`vX.Y.Z` Git tag and the successful **GHCR TEST publication** run ID for
that exact commit. The tag must match the recorded package version and pass
the version policy check. The workflow signs and verifies the release
manifest before the main-only `acr-runtime-release` publisher copies the
retained qualified image to the version tag in GHCR and Azure Container Registry.
The digest verifies the retained image and both version tags. Repeating the
workflow verifies an already published version and refuses a tag pointing to
a different image.
