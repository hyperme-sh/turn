# TURN allocate (path A)

First Panopticon **open product** on the client-mesh services plane. Copied from [`products/template/`](../template/). Mints time-limited TURN REST credentials so s3r.ch (and later peers) can consume a public allocate API. This is **not** Hypermesh rental, not Hyperme.sh, not a Gun seed.

Product noun: **TURN allocate** / path A. Do not invent a marketing name here.

Locks (do not amend): FyberLabs/hypermesh-docs `open-services.md` (2026-09-02); FyberLabs/s3r.ch `docs/durable-graph-and-turn.md` (2026-09-08) URI contract. Integrator shape: [`docs/turn-allocate-v0.md`](docs/turn-allocate-v0.md). Plane spine §C (s3r.ch catalog): [`docs/multi-plane-spine-v0.md`](../../docs/multi-plane-spine-v0.md).

## What this service is

Compose host port **8012**. In-memory / no persist. Control plane only — **does not deploy coturn**. Events on **`controlplane.events.v1`** only; payloads never include `TURN_AUTH_SECRET` or HMAC credentials.

| Piece | Path |
|-------|------|
| Allocate | `POST /api/v1/turn/allocate` |
| Health | `GET /api/v1/health/` |

Auth: marketplace `X-Tenant-ID` + product API key (`X-Api-Key` or Bearer) or a purpose=`service` API-key exchange JWT. Same family as Hypermesh IR purpose grants; this door is machine/service only.

## Run locally

From the repo root (after `uv lock` if you just added this package):

```bash
# TURN_RELAY_HOST must be set explicitly (unset → allocate 503, no turn.example.com).
TURN_RELAY_HOST=turn.test.hyperme.sh docker compose up -d --build postgres kafka turn-service
```

- Health: http://localhost:8012/api/v1/health/
- OpenAPI / Swagger: http://localhost:8012/docs
- Gateway merge: `GATEWAY_TURN_SERVICE_URL` (compose sets it). Merged paths are prefixed `/_upstream/turn/…`.
- Edge / Caddy prefix: `/api/v1/turn*` → :8012.

Without Docker:

```bash
cd products/turn
uv run pytest -q
# Needs TURN_AUTH_SECRET + TURN_RELAY_HOST; DATABASE_URL + optional Kafka for a live process:
uv run python -m turn_service.main
```

## Tests

```bash
cd products/turn && uv run pytest --cov=turn_service --cov-report=term-missing -q
```

HTTP tests disable DB middleware (same idea as the template) so they run without Docker.
