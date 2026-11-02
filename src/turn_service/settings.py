"""Relay hostname, TTL clamp, and shared auth secret.

Control plane only. Does not start coturn. Fail closed if the shared
secret or public relay host is missing — no in-source placeholder
fallback (never invent turn.example.com).
"""

from __future__ import annotations

import ipaddress
import os
from dataclasses import dataclass

TURN_AUTH_SECRET_ENV = "TURN_AUTH_SECRET"
TURN_RELAY_HOST_ENV = "TURN_RELAY_HOST"
TURN_UDP_PORT_ENV = "TURN_UDP_PORT"
TURN_TLS_PORT_ENV = "TURN_TLS_PORT"
TURN_TTL_MAX_SEC_ENV = "TURN_TTL_MAX_SEC"
TURN_INCLUDE_STUN_ENV = "TURN_INCLUDE_STUN"
PUBLIC_STUN_URL = "stun:stun.l.google.com:19302"

DEFAULT_UDP_PORT = 3478
DEFAULT_TLS_PORT = 443
TTL_MIN_SEC = 30
TTL_MAX_SEC_DEFAULT = 3600
TTL_DEFAULT_SEC = 300

_MISSING_SECRET = "TURN_AUTH_SECRET is required"
_MISSING_RELAY_HOST = "TURN_RELAY_HOST is required"
_PRIVATE_RELAY = "TURN relay host must be a public hostname"


class TurnConfigError(Exception):
    """Misconfiguration. Allocate maps this to 503 fail-closed."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class TurnSettings:
    auth_secret: str
    relay_host: str
    udp_port: int
    tls_port: int
    ttl_min_sec: int
    ttl_max_sec: int
    include_public_stun: bool

    def ice_urls(self) -> list[str]:
        host = self.relay_host
        return [
            f"turn:{host}:{self.udp_port}",
            f"turns:{host}:{self.tls_port}",
        ]


def _truthy_env(name: str, default: str = "1") -> bool:
    return (os.environ.get(name) or default).strip().lower() in {"1", "true", "yes", "on"}


def _int_env(name: str, default: int) -> int:
    raw = (os.environ.get(name) or "").strip()
    if not raw:
        return default
    return int(raw)


def _looks_private_or_tailscale(host: str) -> bool:
    """Reject Tailscale / PE-only / loopback so browsers can reach the relay."""

    lowered = host.strip().lower().rstrip(".")
    if not lowered:
        return True
    if lowered in {"localhost", "localhost.localdomain"}:
        return True
    if lowered.endswith(".ts.net") or lowered.endswith(".tailscale.net"):
        return True
    if "%" in lowered:
        lowered = lowered.split("%", 1)[0]
    try:
        ip = ipaddress.ip_address(lowered)
    except ValueError:
        return False
    cgnat = ipaddress.ip_network("100.64.0.0/10")
    return bool(
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_unspecified
        or ip.is_reserved
        or ip in cgnat
    )


def require_public_relay_host(host: str) -> str:
    cleaned = (host or "").strip()
    if not cleaned or _looks_private_or_tailscale(cleaned):
        raise TurnConfigError(_PRIVATE_RELAY)
    return cleaned


def clamp_ttl_sec(requested: int, *, min_sec: int = TTL_MIN_SEC, max_sec: int = TTL_MAX_SEC_DEFAULT) -> int:
    if requested < min_sec:
        return min_sec
    if requested > max_sec:
        return max_sec
    return requested


def load_turn_settings() -> TurnSettings:
    secret = (os.environ.get(TURN_AUTH_SECRET_ENV) or "").strip()
    if not secret:
        raise TurnConfigError(_MISSING_SECRET)
    raw_host = (os.environ.get(TURN_RELAY_HOST_ENV) or "").strip()
    if not raw_host:
        raise TurnConfigError(_MISSING_RELAY_HOST)
    host = require_public_relay_host(raw_host)
    return TurnSettings(
        auth_secret=secret,
        relay_host=host,
        udp_port=_int_env(TURN_UDP_PORT_ENV, DEFAULT_UDP_PORT),
        tls_port=_int_env(TURN_TLS_PORT_ENV, DEFAULT_TLS_PORT),
        ttl_min_sec=TTL_MIN_SEC,
        ttl_max_sec=_int_env(TURN_TTL_MAX_SEC_ENV, TTL_MAX_SEC_DEFAULT),
        include_public_stun=_truthy_env(TURN_INCLUDE_STUN_ENV, "1"),
    )
