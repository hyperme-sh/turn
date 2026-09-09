"""coturn use-auth-secret / TURN REST credentials.

username is ``expiry:id``. Password is HMAC-SHA1 of that username with
the shared secret, then base64. Shared secret stays in env — never Gun,
never product-bus plaintext.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import re
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from turn_service.settings import clamp_ttl_sec

_HINT_SAFE = re.compile(r"[^a-zA-Z0-9._-]+")


@dataclass(frozen=True)
class TurnRestCredential:
    username: str
    credential: str
    expires_at: datetime
    expiry_unix: int
    client_id: str

    def username_expiry(self) -> int:
        head, _, _ = self.username.partition(":")
        return int(head)


def sanitize_client_id(client_hint: str | None) -> str:
    raw = (client_hint or "").strip()
    cleaned = _HINT_SAFE.sub("-", raw).strip("-._")
    if not cleaned:
        return uuid.uuid4().hex
    return cleaned[:64]


def mint_turn_rest_credential(
    *,
    secret: str,
    ttl_sec: int,
    client_hint: str | None,
    now: datetime | None = None,
    ttl_min_sec: int,
    ttl_max_sec: int,
) -> TurnRestCredential:
    when = now or datetime.now(UTC)
    if when.tzinfo is None:
        when = when.replace(tzinfo=UTC)
    clamped = clamp_ttl_sec(ttl_sec, min_sec=ttl_min_sec, max_sec=ttl_max_sec)
    expiry_unix = int(when.timestamp()) + clamped
    client_id = sanitize_client_id(client_hint)
    username = f"{expiry_unix}:{client_id}"
    digest = hmac.new(
        secret.encode("utf-8"),
        username.encode("utf-8"),
        hashlib.sha1,
    ).digest()
    credential = base64.b64encode(digest).decode("ascii")
    expires_at = datetime.fromtimestamp(expiry_unix, tz=UTC)
    return TurnRestCredential(
        username=username,
        credential=credential,
        expires_at=expires_at,
        expiry_unix=expiry_unix,
        client_id=client_id,
    )
