# Contributor guidance

The credential service lives in `src/turn_service`. Preserve tenant authorization, credential lifetime limits, and refusal behavior. See [the API contract](docs/turn-allocate-v0.md).

See [README.md](README.md) for development instructions. Run unit and contract checks in CI.

A version tag identifies a release. Verify downloadable artifacts by their complete digest. Keep per-file checksum manifests out of release contracts.
