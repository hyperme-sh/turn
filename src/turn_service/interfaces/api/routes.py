"""POST /api/v1/turn/allocate — the TURN allocate URI contract."""

from __future__ import annotations

from datetime import UTC, datetime

from starlette.concurrency import run_in_threadpool
from fastapi import APIRouter, HTTPException, Request, status

from turn_service import transport

from turn_service.auth import AllocateUnauthorized, require_allocate_grant
from turn_service.credentials import mint_turn_rest_credential
from turn_service.domain.models import AllocateRequest, AllocateResponse, IceServer
from turn_service.events import ALLOCATE_V1
from turn_service.settings import (
    PUBLIC_STUN_URL,
    TTL_DEFAULT_SEC,
    TurnConfigError,
    clamp_ttl_sec,
    load_turn_settings,
)
from turn_service.tenant import require_tenant_id

router = APIRouter(prefix="/turn", tags=["turn"])

_ALLOCATE_SECURITY = [{"ApiKeyAuth": []}, {"BearerAuth": []}]


@router.post(
    "/allocate",
    response_model=AllocateResponse,
    response_model_by_alias=True,
    status_code=status.HTTP_200_OK,
    openapi_extra={"security": _ALLOCATE_SECURITY},
    summary="Mint time-limited TURN credentials",
    description=(
        "Returns ICE servers with coturn use-auth-secret credentials "
        "(username expiry:id, HMAC-SHA1 password). Product API key or "
        "service exchange or s3rch-web user token, scoped to the tenant. The relay host "
        "must be public. Credentials expire; the shared secret is never returned."
    ),
)
async def allocate_turn(request: Request, body: AllocateRequest) -> AllocateResponse:
    tenant_id = require_tenant_id(request)
    grant = await run_in_threadpool(require_allocate_grant, request)
    if grant.kind == "api_key":
        await transport.validate_key(request, tenant_id)
    try:
        cfg = load_turn_settings()
    except TurnConfigError as exc:
        raise HTTPException(status_code=503, detail=exc.reason) from exc

    ttl_sec = clamp_ttl_sec(
        body.ttl_sec,
        min_sec=cfg.ttl_min_sec,
        max_sec=cfg.ttl_max_sec,
    )
    timing = {}
    hint = body.client_hint or grant.subject
    if grant.expires_at is not None:
        now = datetime.now(UTC)
        timing["now"] = now
        hint = grant.subject
        ttl_sec = min(ttl_sec, TTL_DEFAULT_SEC, grant.expires_at - int(now.timestamp()))
        if ttl_sec < cfg.ttl_min_sec:
            raise AllocateUnauthorized("Refresh the browser access token")
    minted = mint_turn_rest_credential(
        **timing,
        secret=cfg.auth_secret,
        ttl_sec=ttl_sec,
        client_hint=hint,
        ttl_min_sec=cfg.ttl_min_sec,
        ttl_max_sec=cfg.ttl_max_sec,
    )
    ice_servers = [
        IceServer(
            urls=cfg.ice_urls(),
            username=minted.username,
            credential=minted.credential,
        )
    ]
    if cfg.include_public_stun:
        ice_servers.append(IceServer(urls=[PUBLIC_STUN_URL]))

    if grant.kind != "browser":
        # Redacted: never put HMAC credential or TURN_AUTH_SECRET on the bus.
        await transport.publish(
            tenant_id=tenant_id,
            event_type=ALLOCATE_V1,
            payload={
                "ttl_sec": ttl_sec,
                "expires_at": minted.expires_at.isoformat(),
                "client_id": minted.client_id,
                "relay_host": cfg.relay_host,
                "grant_kind": grant.kind,
            },
        )
    return AllocateResponse(ice_servers=ice_servers, expires_at=minted.expires_at)
