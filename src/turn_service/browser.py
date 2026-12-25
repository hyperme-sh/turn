"""Endpoint-local verification for the s3r.ch browser access token."""

from __future__ import annotations

import hashlib
import os
import re
from functools import lru_cache
from urllib.parse import urlsplit

import jwt
from controlplane_identity.account_lifecycle import require_open_account
from controlplane_identity.nightly import require_original_run

CLIENT = "s3rch-web"
# Match the s3rch-web issuer SeaLookup and ACL credential-source contract.
# Both use P-384 coordinates (48 bytes each), independent of stock Gun defaults.
SEA = re.compile(r"[A-Za-z0-9_-]{64}\.[A-Za-z0-9_-]{64}")
TENANT_CLAIMS = ("https://spanopticon.dev/tenant_id", "tenant_id")


@lru_cache(maxsize=1)
def _keys(url: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(url, timeout=3)


def _https_setting(name: str) -> str:
    value = os.environ.get(name, "")
    url = urlsplit(value)
    if (url.scheme != "https" or not url.hostname or url.username is not None
            or url.password is not None or url.fragment or url.query):
        raise ValueError("Missing issuer configuration")
    return value


def _has_user_authority(claims: dict, tenant: str) -> bool:
    if (claims["typ"] != "Bearer" or claims["azp"] != CLIENT or "purpose" in claims
            or "spanopticon_auth" in claims or type(claims["exp"]) is not int
            or not isinstance(claims["sub"], str) or not claims["sub"].strip()
            or not isinstance(claims["scope"], str) or "turn:allocate" not in claims["scope"].split()):
        return False
    if any(claims.get(key, tenant) != tenant for key in TENANT_CLAIMS):
        return False
    return all(isinstance(claims[k], str) and SEA.fullmatch(claims[k]) for k in ("principal", "currentKey"))


def browser_identity(token: str, tenant: str) -> tuple[str, int] | None:
    """Run in a worker thread, including JWKS and the shared account check."""
    if os.environ.get("S3RCH_SPANOPTICON_TENANT_ID") != tenant:
        return None
    try:
        issuer = _https_setting("KEYCLOAK_ISSUER")
        jwks = _https_setting("KEYCLOAK_JWKS_URL")
        signing_key = _keys(jwks).get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token, signing_key.key, algorithms=["RS256"], issuer=issuer, audience=CLIENT,
            options={"require": ["iss", "sub", "iat", "exp", "aud", "azp", "typ",
                                 "scope", "principal", "currentKey"]},
        )
        if not _has_user_authority(claims, tenant):
            return None
        bound = {**claims, "tenant_id": tenant}
        require_original_run(bound)
        require_open_account(bound)
        # Do not expose the Keycloak subject or SEA keys to relay peers.
        identity = "\0".join((issuer, tenant, claims["sub"])).encode()
        return hashlib.sha256(identity).hexdigest(), claims["exp"]
    except (jwt.PyJWTError, ValueError, TypeError, OverflowError):
        return None
