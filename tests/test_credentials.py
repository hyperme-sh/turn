"""Pure TURN cases from the imported suite; HTTP integration remains separate."""
from base64 import b64encode
from datetime import UTC, datetime
import pytest
from turn_service.credentials import mint_turn_rest_credential
from turn_service.settings import (TTL_MIN_SEC, TTL_MAX_SEC_DEFAULT, TurnConfigError, clamp_ttl_sec, load_turn_settings, require_public_relay_host)
_SECRET = "test-turn-auth-secret"
# Known coturn REST credential for the fixture secret and expiry username.
_CREDENTIAL_USERNAME = "1788919500:s3rch-peer"
_EXPECTED_MAC = bytes.fromhex("46e173a41ca97adb79e17d94dfd79f90b22c79e3")

@pytest.fixture(autouse=True)
def turn_environment(monkeypatch):
    monkeypatch.setenv("TURN_AUTH_SECRET", _SECRET)
    monkeypatch.setenv("TURN_RELAY_HOST", "turn.test.example")
    monkeypatch.setenv("TURN_INCLUDE_STUN", "1")
    monkeypatch.setenv("TURN_TTL_MAX_SEC", "3600")

def test_clamp_ttl_bounds():
    assert clamp_ttl_sec(1) == TTL_MIN_SEC
    assert clamp_ttl_sec(86_400) == TTL_MAX_SEC_DEFAULT
    assert clamp_ttl_sec(300) == 300

def test_public_relay_host_rejects_tailscale_and_private():
    require_public_relay_host("turn.example.com")
    with pytest.raises(TurnConfigError):
        require_public_relay_host("100.64.1.2")
    with pytest.raises(TurnConfigError):
        require_public_relay_host("10.0.0.8")
    with pytest.raises(TurnConfigError):
        require_public_relay_host("relay.ts.net")
    with pytest.raises(TurnConfigError):
        require_public_relay_host("127.0.0.1")

def test_missing_secret_fail_closed(monkeypatch):
    monkeypatch.delenv("TURN_AUTH_SECRET", raising=False)
    with pytest.raises(TurnConfigError) as exc:
        load_turn_settings()
    assert "TURN_AUTH_SECRET" in exc.value.reason

def test_missing_relay_host_fail_closed(monkeypatch):
    monkeypatch.delenv("TURN_RELAY_HOST", raising=False)
    with pytest.raises(TurnConfigError) as exc:
        load_turn_settings()
    assert "TURN_RELAY_HOST" in exc.value.reason
    assert "turn.example.com" not in exc.value.reason
    assert "turn.example.com" not in str(exc.value)

def test_blank_relay_host_fail_closed(monkeypatch):
    monkeypatch.setenv("TURN_RELAY_HOST", "   ")
    with pytest.raises(TurnConfigError) as exc:
        load_turn_settings()
    assert "TURN_RELAY_HOST" in exc.value.reason
    assert "turn.example.com" not in exc.value.reason

def test_explicit_relay_host_used(monkeypatch):
    monkeypatch.setenv("TURN_RELAY_HOST", "turn.test.hyperme.sh")
    cfg = load_turn_settings()
    assert cfg.relay_host == "turn.test.hyperme.sh"
    urls = cfg.ice_urls()
    assert urls == [
        "turn:turn.test.hyperme.sh:3478",
        "turns:turn.test.hyperme.sh:443",
    ]
    assert all("turn.example.com" not in u for u in urls)

def test_credential_shape_expiry_id():
    now = datetime(2026, 9, 9, 2, 0, 0, tzinfo=UTC)
    minted = mint_turn_rest_credential(
        secret=_SECRET,
        ttl_sec=300,
        client_hint="s3rch-peer",
        now=now,
        ttl_min_sec=TTL_MIN_SEC,
        ttl_max_sec=TTL_MAX_SEC_DEFAULT,
    )
    expiry, _, client_id = minted.username.partition(":")
    assert expiry.isdigit()
    assert client_id == "s3rch-peer"
    assert minted.username_expiry() == int(now.timestamp()) + 300
    assert int(minted.expires_at.timestamp()) == minted.username_expiry()
    assert minted.username == _CREDENTIAL_USERNAME
    assert minted.credential == b64encode(_EXPECTED_MAC).decode("ascii")
