# s3r.ch browser relay allocation

The static client posts JSON `{"ttlSec":300}` to `POST /api/v1/turn/allocate`
with the signed-in user's bearer access token. See the
[allocation response](../turn-allocate-v0.md) and
[Spanopticon browser contracts](https://github.com/hyperme-sh/spanopticon/blob/main/docs/s3rch-interfaces.md).
The [delivery order](https://github.com/hyperme-sh/docs/blob/main/architecture/delivery-shapes.md)
places tenant binding and CORS at the edge.

Keep the upstream private. Edge permits the exact registered s3r.ch origins,
refuses caller tenant selection, and supplies `X-Tenant-ID`. TURN requires
that ID to match the operator's `S3RCH_SPANOPTICON_TENANT_ID` and checks both
tenant claim forms when present. Set `KEYCLOAK_ISSUER` and `KEYCLOAK_JWKS_URL`
to trusted HTTPS endpoints. Missing settings disable browser access.

TURN verifies the signature, issuer, expiry, issued time, `typ=Bearer`,
audience and authorized party `s3rch-web`, subject, SEA `principal` and
`currentKey` fields, and `turn:allocate` scope. Account closure and TEST
identity restrictions still apply. The relay username uses a pseudonym
derived from the issuer, tenant and subject. Browser hints are ignored.
The credential expires within five minutes, the configured maximum and the
access token's remaining lifetime. Refresh the token if less than 30 seconds
remain. Failed authorization returns 401. Relay configuration errors return 503.

Browser allocations use the existing HTTP metrics and skip the per-request
SQL session and service event publisher. Service callers retain their
allocation event behavior. Plane [#28](https://github.com/hyperme-sh/plane/issues/28)
tracks shared data access and event handoffs.

## Plane and Events

Browser requests retain issuer, tenant and scope verification and need neither
a database nor an event publisher. Product keys require HYPERMESH_PLANE_URL
and API_KEYS_INTERNAL_TOKEN for POST /api/v1/internal/validate. Exchange JWTs
retain local verification. Both machine paths require EVENTS_URL and
TURN_EVENTS_TOKEN for the turn producer. A failed or mismatched POST /events
receipt withholds the allocation. No TURN secret is sent to either endpoint.
