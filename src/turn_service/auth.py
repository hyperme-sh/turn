"""TURN access for authenticated browser users and existing service callers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from fastapi import HTTPException, Request

from turn_service.browser import browser_identity
from turn_service.tenant import require_tenant_id

ALLOCATE_AUTH_REQUIRED = "product API key required"
ALLOCATE_PURPOSE_REQUIRED = "purpose service API key required"
ALLOCATE_PURPOSE_SERVICE = "service"
TENANT_CLAIM = "https://spanopticon.dev/tenant_id"

DEVICE_SECRET_HEAD = "hm_dev_"
GATEWAY_SECRET_HEAD = "hm_gw_"
SITE_TOKEN_HEAD = "hm_site_"
TICKET_PREFIX = "hm1."


class AllocateUnauthorized(HTTPException):
    def __init__(self, detail: str = ALLOCATE_AUTH_REQUIRED) -> None:
        super().__init__(status_code=401, detail=detail)


@dataclass(frozen=True)
class AllocateGrant:
    kind: Literal["api_key", "exchange_jwt", "browser"]
    subject: str
    purpose: str
    expires_at: int | None = None


def looks_like_jwt(token: str) -> bool:
    if token.startswith((GATEWAY_SECRET_HEAD, DEVICE_SECRET_HEAD, SITE_TOKEN_HEAD, TICKET_PREFIX)):
        return False
    parts = token.split(".")
    return len(parts) == 3 and all(parts)


def looks_like_api_key(token: str) -> bool:
    if token.startswith((GATEWAY_SECRET_HEAD, DEVICE_SECRET_HEAD, SITE_TOKEN_HEAD, TICKET_PREFIX)):
        return False
    if looks_like_jwt(token):
        return False
    if "." not in token:
        return False
    prefix, secret = token.split(".", 1)
    return bool(prefix) and bool(secret)


def _bearer(request: Request) -> str | None:
    raw = request.headers.get("Authorization")
    if not raw:
        return None
    scheme, _, token = raw.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return None
    return token.strip()


def is_jwt_allocation(request: Request) -> bool:
    return (request.method == "POST" and request.scope["path"] == "/api/v1/turn/allocate"
            and looks_like_jwt(_bearer(request) or ""))


def _api_key_header(request: Request) -> str | None:
    raw = request.headers.get("X-Api-Key") or request.headers.get("x-api-key")
    if not raw or not raw.strip():
        return None
    return raw.strip()


def product_key(request: Request) -> str:
    return _bearer(request) or _api_key_header(request) or ""


def _forbidden_identity(token: str) -> bool:
    return token.startswith((GATEWAY_SECRET_HEAD, DEVICE_SECRET_HEAD, SITE_TOKEN_HEAD, TICKET_PREFIX))


def _subject_from_api_key(token: str) -> str:
    return token.split(".", 1)[0]


def _subject_from_jwt(claims: dict[str, Any]) -> str:
    raw = claims.get("sub")
    if raw:
        return str(raw)
    return "service"


def _tenant_matches(claims: dict[str, Any], tenant_id: str) -> bool:
    raw = claims.get(TENANT_CLAIM) or claims.get("tenant_id")
    if raw is None:
        return True
    return str(raw) == tenant_id


def _exchange_jwt_claims(token: str) -> dict[str, Any] | None:
    """Local decode of the gateway-minted API-key session JWT. Not Keycloak."""

    try:
        from controlplane_identity.security.api_key_exchange_jwt import (
            try_decode_api_key_session_jwt,
        )
    except Exception:
        return None
    return try_decode_api_key_session_jwt(token)


def require_allocate_grant(request: Request) -> AllocateGrant:
    """Verify issuer credentials before any allocation."""
    if any(len(request.headers.getlist(key)) > 1 for key in ("authorization", "x-tenant-id", "x-api-key")):
        raise AllocateUnauthorized()

    tenant_id = require_tenant_id(request)
    bearer = _bearer(request)
    header_key = _api_key_header(request)

    if bearer:
        if _forbidden_identity(bearer):
            raise AllocateUnauthorized()
        if looks_like_jwt(bearer):
            claims = _exchange_jwt_claims(bearer)
            if claims is None:
                identity = None if header_key else browser_identity(bearer, str(tenant_id))
                if identity is None:
                    raise AllocateUnauthorized()
                subject, expires = identity
                return AllocateGrant(kind="browser", subject=subject, purpose="turn:allocate", expires_at=expires)
            if not _tenant_matches(claims, str(tenant_id)):
                raise AllocateUnauthorized()
            purpose = str(claims.get("purpose") or "").strip().lower()
            if purpose != ALLOCATE_PURPOSE_SERVICE:
                raise AllocateUnauthorized(ALLOCATE_PURPOSE_REQUIRED)
            return AllocateGrant(
                kind="exchange_jwt",
                subject=_subject_from_jwt(claims),
                purpose=ALLOCATE_PURPOSE_SERVICE,
            )
        if looks_like_api_key(bearer):
            return AllocateGrant(
                kind="api_key",
                subject=_subject_from_api_key(bearer),
                purpose=ALLOCATE_PURPOSE_SERVICE,
            )
        raise AllocateUnauthorized()

    if header_key:
        if _forbidden_identity(header_key) or not looks_like_api_key(header_key):
            raise AllocateUnauthorized()
        return AllocateGrant(
            kind="api_key",
            subject=_subject_from_api_key(header_key),
            purpose=ALLOCATE_PURPOSE_SERVICE,
        )

    raise AllocateUnauthorized()
