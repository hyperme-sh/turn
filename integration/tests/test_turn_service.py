from __future__ import annotations

from base64 import b64encode
from datetime import UTC, datetime
from functools import partial

import pytest

from turn_service.auth import ALLOCATE_AUTH_REQUIRED, ALLOCATE_PURPOSE_REQUIRED
from turn_service.credentials import mint_turn_rest_credential
from turn_service.events import ALLOCATE_V1
from turn_service.interfaces.api import routes
from turn_service.settings import PUBLIC_STUN_URL, TTL_MAX_SEC_DEFAULT

# Keep in sync with tests/conftest.py. Do not `from tests.conftest import …` —
# after `uv sync --all-packages` that name resolves to another workspace
# member's tests/ (CI: core/acl-service) and collection fails.
_SECRET = "test-turn-auth-secret"
_HOST = "turn.test.example"
_CREDENTIAL_TIME = datetime(2026, 9, 9, 2, 0, tzinfo=UTC)
# Known coturn REST credential for the fixture secret and expiry username.
_CREDENTIAL_USERNAME = "1788919500:s3rch-peer"
_EXPECTED_MAC = bytes.fromhex("46e173a41ca97adb79e17d94dfd79f90b22c79e3")


@pytest.mark.asyncio
async def test_health(http_client):
    r = await http_client.get("/api/v1/health/")
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "Ok"


@pytest.mark.asyncio
async def test_allocate_happy_path(http_client, tenant_headers, tenant_a, event_sink, monkeypatch):
    monkeypatch.setattr(routes, "mint_turn_rest_credential", partial(mint_turn_rest_credential, now=_CREDENTIAL_TIME))
    r = await http_client.post(
        "/api/v1/turn/allocate",
        headers=tenant_headers,
        json={"ttlSec": 300, "clientHint": "s3rch-peer"},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert "iceServers" in body
    assert "expiresAt" in body
    turn = body["iceServers"][0]
    assert any(u.startswith("turn:") for u in turn["urls"])
    assert any(u.startswith("turns:") for u in turn["urls"])
    assert all(_HOST in u for u in turn["urls"])
    expiry, _, client_id = turn["username"].partition(":")
    assert expiry.isdigit()
    assert client_id == "s3rch-peer"
    assert turn["username"] == _CREDENTIAL_USERNAME
    assert turn["credential"] == b64encode(_EXPECTED_MAC).decode("ascii")
    expires_unix = int(datetime.fromisoformat(body["expiresAt"]).timestamp())
    assert expires_unix == int(expiry)
    stun = body["iceServers"][1]
    assert PUBLIC_STUN_URL in stun["urls"]
    assert event_sink
    assert event_sink[0]["event_type"] == ALLOCATE_V1
    assert event_sink[0]["tenant_id"] == tenant_a
    payload = event_sink[0]["payload"]
    assert payload["ttl_sec"] == 300
    assert "credential" not in payload
    assert _SECRET not in str(payload)
    assert turn["credential"] not in str(payload)


@pytest.mark.asyncio
async def test_allocate_unauth_401(http_client, tenant_a):
    r = await http_client.post(
        "/api/v1/turn/allocate",
        headers={"X-Tenant-ID": str(tenant_a)},
        json={"ttlSec": 300},
    )
    assert r.status_code == 401
    assert r.json()["detail"] == ALLOCATE_AUTH_REQUIRED


@pytest.mark.asyncio
async def test_allocate_missing_tenant_400(http_client):
    r = await http_client.post(
        "/api/v1/turn/allocate",
        headers={"X-Api-Key": "pk_test.turn-service"},
        json={"ttlSec": 300},
    )
    assert r.status_code == 400


@pytest.mark.asyncio
async def test_allocate_ttl_clamp(http_client, tenant_headers):
    r = await http_client.post(
        "/api/v1/turn/allocate",
        headers=tenant_headers,
        json={"ttlSec": 86_400},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    username = body["iceServers"][0]["username"]
    expiry = int(username.split(":", 1)[0])
    expires_unix = int(datetime.fromisoformat(body["expiresAt"]).timestamp())
    assert expiry == expires_unix
    now = int(datetime.now(UTC).timestamp())
    assert TTL_MAX_SEC_DEFAULT - 5 <= expiry - now <= TTL_MAX_SEC_DEFAULT + 5


@pytest.mark.asyncio
async def test_allocate_missing_secret_fail_closed(http_client, tenant_headers, monkeypatch):
    monkeypatch.delenv("TURN_AUTH_SECRET", raising=False)
    r = await http_client.post(
        "/api/v1/turn/allocate",
        headers=tenant_headers,
        json={"ttlSec": 300},
    )
    assert r.status_code == 503
    assert "TURN_AUTH_SECRET" in r.json()["detail"]


@pytest.mark.asyncio
async def test_allocate_missing_relay_host_fail_closed(http_client, tenant_headers, monkeypatch):
    monkeypatch.delenv("TURN_RELAY_HOST", raising=False)
    r = await http_client.post(
        "/api/v1/turn/allocate",
        headers=tenant_headers,
        json={"ttlSec": 300},
    )
    assert r.status_code == 503
    body = r.json()
    assert "TURN_RELAY_HOST" in body["detail"]
    assert "turn.example.com" not in r.text
    assert "iceServers" not in body


@pytest.mark.asyncio
async def test_allocate_service_exchange_jwt(http_client, tenant_a):
    from api.infrastructure.security.api_key_exchange_jwt import mint_api_key_session_jwt

    token = mint_api_key_session_jwt(
        key_record_id=tenant_a,
        tenant_id=tenant_a,
        scopes=["turn:allocate"],
        purpose="service",
    )
    r = await http_client.post(
        "/api/v1/turn/allocate",
        headers={
            "X-Tenant-ID": str(tenant_a),
            "Authorization": f"Bearer {token}",
        },
        json={"ttlSec": 120, "clientHint": "next-app"},
    )
    assert r.status_code == 200, r.text
    username = r.json()["iceServers"][0]["username"]
    assert username.endswith(":next-app")


@pytest.mark.asyncio
async def test_allocate_rejects_ir_and_renter_purpose(http_client, tenant_a):
    from api.infrastructure.security.api_key_exchange_jwt import mint_api_key_session_jwt

    for purpose in ("ir", "renter"):
        token = mint_api_key_session_jwt(
            key_record_id=tenant_a,
            tenant_id=tenant_a,
            scopes=["turn:allocate"],
            purpose=purpose,
        )
        r = await http_client.post(
            "/api/v1/turn/allocate",
            headers={
                "X-Tenant-ID": str(tenant_a),
                "Authorization": f"Bearer {token}",
            },
            json={"ttlSec": 120},
        )
        assert r.status_code == 401, purpose
        assert r.json()["detail"] == ALLOCATE_PURPOSE_REQUIRED


@pytest.mark.asyncio
async def test_openapi_includes_allocate(http_client):
    r = await http_client.get("/openapi.json")
    assert r.status_code == 200
    spec = r.json()
    assert "/api/v1/health/" in spec["paths"]
    assert "/api/v1/turn/allocate" in spec["paths"]
    schemas = spec["components"]["schemas"]
    assert "AllocateRequest" in schemas
    assert "ttlSec" in schemas["AllocateRequest"]["properties"]
    assert "clientHint" in schemas["AllocateRequest"]["properties"]
    assert "AllocateResponse" in schemas
    assert "iceServers" in schemas["AllocateResponse"]["properties"]
    assert "expiresAt" in schemas["AllocateResponse"]["properties"]
    schemes = spec["components"]["securitySchemes"]
    assert "ApiKeyAuth" in schemes
    assert schemes["ApiKeyAuth"]["name"] == "X-Api-Key"
