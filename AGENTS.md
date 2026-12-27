# Contributor guidance

Standing org-wide rules live in [FyberLabs/infra/AGENTS.md](https://github.com/FyberLabs/infra/blob/main/AGENTS.md) (including R56 for per-service feature docs under `docs/features/<slug>.md`). Public architecture and roadmap: [hyperme-sh/docs](https://github.com/hyperme-sh/docs).

The credential service lives in `src/turn_service`. Preserve tenant authorization, credential lifetime limits, and refusal behavior. See [the API contract](docs/turn-allocate-v0.md).

## Build and test

Python 3.13 and uv 0.11.26. See [README.md](README.md) for paths and container preparation.

```sh
bash scripts/check-artifacts.sh
bash scripts/check-package.sh --fixtures
```

Run unit and contract checks in CI locally via the commands above.
