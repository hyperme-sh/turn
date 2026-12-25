"""Offline ASGI contracts with a fixture issuer and no relay, SQL or HTTP dependencies."""
from datetime import datetime
import time
from types import SimpleNamespace
from uuid import uuid4

from cryptography.hazmat.primitives.asymmetric import rsa
import jwt
import pytest

from turn_service import browser

ALLOCATE = "/api/v1/turn/allocate"
ISSUER = "https://issuer.example.test/realms/controlplane"


@pytest.fixture(scope="module")
def signer():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture
def authorize(signer, monkeypatch, tenant_a):
    monkeypatch.setenv("KEYCLOAK_ISSUER", ISSUER)
    monkeypatch.setenv("KEYCLOAK_JWKS_URL", ISSUER + "/protocol/openid-connect/certs")
    monkeypatch.setenv("S3RCH_SPANOPTICON_TENANT_ID", str(tenant_a))
    monkeypatch.setattr(browser, "_keys", lambda _: SimpleNamespace(
        get_signing_key_from_jwt=lambda token: SimpleNamespace(key=signer.public_key())))
    now = int(time.time())

    def headers(**changes):
        claims = dict(iss=ISSUER, azp="s3rch-web", aud=["s3rch-web"], typ="Bearer",
                      sub="signed-in-user", iat=now, exp=now+900, scope="openid turn:allocate",
                      principal="a"*64+"."+"b"*64, currentKey="c"*64+"."+"d"*64)
        claims.update(changes)
        token = jwt.encode(claims, signer, algorithm="RS256")
        return {"Authorization": "Bearer " + token, "X-Tenant-ID": str(tenant_a)}
    return headers


@pytest.mark.asyncio
async def test_browser_expiry_and_subject(http_client, event_sink, authorize):
    expires = int(time.time()) + 70
    identifiers = []
    for sub in ("signed-in-user", "signed-in-user", "someone-else"):
        r = await http_client.post(ALLOCATE, headers=authorize(sub=sub, exp=expires),
                                   json={"ttlSec": 600, "clientHint": str(uuid4())})
        assert r.status_code == 200
        body = r.json()
        expiry, identity = body["iceServers"][0]["username"].split(":")
        assert int(expiry) == int(datetime.fromisoformat(body["expiresAt"]).timestamp()) == expires
        assert sub not in identity
        identifiers.append(identity)
    assert identifiers[0] == identifiers[1] != identifiers[2]
    assert event_sink == []


@pytest.mark.asyncio
async def test_browser_ttl_cap(http_client, authorize):
    start = int(time.time())
    r = await http_client.post(ALLOCATE, headers=authorize(), json={"ttlSec": 3600})
    assert r.status_code == 200
    expiry = int(datetime.fromisoformat(r.json()["expiresAt"]).timestamp())
    assert start + 300 <= expiry <= int(time.time()) + 300


@pytest.mark.asyncio
@pytest.mark.parametrize("changes", [
    {"iss": "https://other.example.test"}, {"sub": ""}, {"typ": "ID"}, {"exp": 1},
    {"aud": "account"}, {"azp": "controlplane-frontend"}, {"scope": "turn:allocate-extra"},
    {"purpose": "service"}, {"tenant_id": "other"}, {"principal": None}, {"currentKey": "other"},
    {"principal": "a"*43+"."+"b"*43},
    {"https://spanopticon.dev/tenant_id": "other"}, {"nightly_run": {}},
])
async def test_reject_unrelated_claims(http_client, authorize, changes):
    r = await http_client.post(ALLOCATE, headers=authorize(**changes), json={"ttlSec": 300})
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_reject_unbound_tenant_and_mixed_credentials(http_client, authorize, monkeypatch):
    headers = authorize()
    for extra in ({"X-Tenant-ID": str(uuid4())}, {"X-Api-Key": "example.invalid"}):
        r = await http_client.post(ALLOCATE, headers=headers | extra, json={"ttlSec": 300})
        assert r.status_code == 401
    monkeypatch.delenv("S3RCH_SPANOPTICON_TENANT_ID")
    r = await http_client.post(ALLOCATE, headers=headers, json={"ttlSec": 300})
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_reject_near_expiry_and_wrong_signer(http_client, authorize, monkeypatch):
    r = await http_client.post(ALLOCATE, headers=authorize(exp=int(time.time())+15), json={"ttlSec": 30})
    assert r.status_code == 401
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    monkeypatch.setattr(browser, "_keys", lambda _: SimpleNamespace(
        get_signing_key_from_jwt=lambda token: SimpleNamespace(key=other.public_key())))
    r = await http_client.post(ALLOCATE, headers=authorize(), json={"ttlSec": 300})
    assert r.status_code == 401
