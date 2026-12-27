# TURN allocate v0

Integrator contract for clients of the TURN allocation service.

## Endpoint

```
POST /api/v1/turn/allocate
```

The service path is `/api/v1/turn/allocate`. A reverse proxy may expose the same
path; deployment-specific ports and upstream addresses are operator configuration.

### Auth

Signed-in s3r.ch users send their bearer token to the edge. See the
[browser contract](features/browser-allocation.md) for tenant binding,
required scope and the five-minute credential limit.

Machine callers continue to use the following service credentials.

| Header | Required | Notes |
| --- | --- | --- |
| `X-Tenant-ID` | yes | Tenant UUID |
| `X-Api-Key` | one of | `prefix.secret` product API key. Keep this **server-side**; never put it in browser storage or public frontend configuration. |
| `Authorization: Bearer` | one of | Same API key, **or** a gateway-minted API-key exchange JWT with `purpose=service` |

Rejects: missing key (401), Hypermesh `hm_gw_` / `hm_dev_` / `hm_site_` / `hm1.` identities, exchange JWT with `purpose=renter` or `purpose=ir`.

The service validates tenant and allocation authority even when a gateway also
checks the request. Plane validates product keys as active organization
keys with renter purpose for the selected tenant. A gateway session must explicitly have `purpose=service`.

### Request

```json
{
  "ttlSec": 300,
  "clientHint": "client-peer"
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
        "turn:relay.example.net:3478",
        "turns:relay.example.net:443"
      ],
      "username": "1788919500:client-peer",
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
- Credential is `base64(HMAC-SHA1(TURN_AUTH_SECRET, username))` to match coturn's
  `use-auth-secret` mode. Keep the MAC algorithm aligned with the relay's verifier.
- `expiresAt` is that same unix expiry as UTC.
- Public STUN is included by default (`TURN_INCLUDE_STUN=1`). Clients may also keep Google STUN themselves. STUN ≠ TURN.

### ICE usage

```ts
const { iceServers, expiresAt } = await allocate(...)
pc = new RTCPeerConnection({ iceServers })
// Re-allocate before expiresAt. Keep credentials ephemeral.
```

Handle allocation failure explicitly. STUN alone does not provide relay access.

## Config

| Env | Role |
| --- | --- |
| `TURN_AUTH_SECRET` | Shared coturn `use-auth-secret`. **Fail closed** if missing (503). Never commit it or put it on the event bus. |
| `TURN_RELAY_HOST` | Public hostname for `turn:` / `turns:` URLs. **Fail closed** if missing (503). Local/dev and lab must set this explicitly (e.g. `relay.example.net`). No `turn.example.com` placeholder default. |
| `TURN_UDP_PORT` | Default `3478` |
| `TURN_TLS_PORT` | Default `443` |
| `TURN_TTL_MAX_SEC` | Default `3600` |
| `TURN_INCLUDE_STUN` | Default on |

## Deployment boundary

The API does not deploy coturn, provision networking, or issue browser identity.
Operators supply a reachable public relay hostname and a matching coturn shared
secret. Tailnet and private IP relay hosts are refused. A deployment address change
must preserve the allocation path and JSON contract.
