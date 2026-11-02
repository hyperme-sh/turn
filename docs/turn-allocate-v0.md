# TURN allocate v0

Integrator contract for s3r.ch (and later peers). In-repo only. Do not copy this onto s3r.ch pages.

Design references: FyberLabs/hypermesh-docs `open-services.md` (2026-09-02); FyberLabs/s3r.ch `docs/durable-graph-and-turn.md` (2026-09-08) **URI contract** section. This service is the Panopticon TURN allocate. A standalone interim coturn in infra is out of this repo; if it exists later it must mint the same JSON so cutover is DNS/config. Plane spine: [`docs/multi-plane-spine-v0.md`](../../../docs/multi-plane-spine-v0.md) §C — TURN-class allocate. Browsers do not get Hypermesh WG.

## Endpoint

```
POST /api/v1/turn/allocate
```

Compose host **8012**. Gateway edge prefix `/api/v1/turn`. Merged OpenAPI id `turn` (`/_upstream/turn/…`).

### Auth

Reuse Panopticon product patterns (marketplace tenant + API key / purpose grant), same family as Hypermesh IR — **machine/service**, not a Hypermesh lease.

| Header | Required | Notes |
| --- | --- | --- |
| `X-Tenant-ID` | yes | Marketplace tenant UUID |
| `X-Api-Key` | one of | `prefix.secret` product API key. Hold this **server-side** in the Next app (or a thin product client). Never Gun. Never `localStorage`. Never `NEXT_PUBLIC_*`. |
| `Authorization: Bearer` | one of | Same API key, **or** a gateway-minted API-key exchange JWT with `purpose=service` |

Rejects: missing key (401), Hypermesh `hm_gw_` / `hm_dev_` / `hm_site_` / `hm1.` identities, exchange JWT with `purpose=renter` or `purpose=ir`.

**s3r.ch SIWE hop (later, not this slice):** s3r.ch login stays SIWE on the s3r.ch origin. That app verifies the session itself, then the **Next server** calls allocate with the product API key. SIWE is not a Panopticon login. Do not use Keycloak as s3r.ch login. Wallet door (SIWE↔Keycloak) stays parked.

Production gateway already validates `X-Api-Key` via `api-keys-service` and can mint the exchange JWT. This service also gates so it can run standalone for tests.

### Request

```json
{
  "ttlSec": 300,
  "clientHint": "s3rch-peer"
}
```

| Field | Type | Notes |
| --- | --- | --- |
| `ttlSec` | int ≥ 1 | Requested lifetime. Clamped to **30–3600** seconds (minutes, not days). `TURN_TTL_MAX_SEC` can lower the max. |
| `clientHint` | string, optional | Becomes the `id` in `username`. Sanitized `[A-Za-z0-9._-]`, max 64. Default: grant subject / random hex. |

### Response

```json
{
  "iceServers": [
    {
      "urls": [
        "turn:turn.test.hyperme.sh:3478",
        "turns:turn.test.hyperme.sh:443"
      ],
      "username": "1757383200:s3rch-peer",
      "credential": "<base64 HMAC-SHA1>"
    },
    {
      "urls": ["stun:stun.l.google.com:19302"]
    }
  ],
  "expiresAt": "2026-09-09T02:05:00+00:00"
}
```

- `urls` are on a **public** relay hostname (`TURN_RELAY_HOST`). Never Tailscale / PE-only / RFC1918.
- Username is coturn REST: `expiry:id` where `expiry` is unix seconds.
- Credential is `base64(HMAC-SHA1(TURN_AUTH_SECRET, username))`.
- `expiresAt` is that same unix expiry as UTC.
- Public STUN is included by default (`TURN_INCLUDE_STUN=1`). Clients may also keep Google STUN themselves. STUN ≠ TURN.

### ICE usage

```ts
const { iceServers, expiresAt } = await allocate(...)
pc = new RTCPeerConnection({ iceServers })
// Re-allocate before expiresAt. Do not persist credential on Gun.
```

Unsigned / failed allocate: keep STUN + `/gun` (s3r.ch already does this). Do not change live ICE in this PR.

## Config

| Env | Role |
| --- | --- |
| `TURN_AUTH_SECRET` | Shared coturn `use-auth-secret`. **Fail closed** if missing (503). Not git, not Gun, not the event bus. |
| `TURN_RELAY_HOST` | Public hostname for `turn:` / `turns:` URLs. **Fail closed** if missing (503). Local/dev and lab must set this explicitly (e.g. `turn.test.hyperme.sh`). No `turn.example.com` placeholder default. |
| `TURN_UDP_PORT` | Default `3478` |
| `TURN_TLS_PORT` | Default `443` |
| `TURN_TTL_MAX_SEC` | Default `3600` |
| `TURN_INCLUDE_STUN` | Default on |

## Non-goals (this product / this PR)

- No coturn process, Terraform, NSG, or GHCR relay image
- No live s3r.ch ICE change
- No wallet door / SIWE↔Keycloak
- No oracles/validators on this door (next open product: `products/oracles`)
- No crypto payments
- No Hypermesh WG / Tailscale as browser relay
- No Gun seed / snapshot on this product
- No marketplace features, no Hypermesh lease/Checkout/Stripe on this door
- No customer multi-tenant routers or a second marketplace
- Azure App Service stays the s3r.ch **seed peer**, not TURN

## Graduation

A standalone lab relay, if one is ever run, must mint this same path and JSON. Cutover is allocate **base URL** and/or ICE hostname (CNAME), not a second client protocol. Metering / paid access can come later; the API stays public/open so others can sell the same shape.

Sequence: TURN allocate (this) → oracles → crypto payments. Wallet door parked.
