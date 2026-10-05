from __future__ import annotations

import uuid

import pytest

from api.core import config as api_config
from api.infrastructure.security import keycloak_jwt as kc_jwt

# Keep in sync with tests/test_turn_service.py (_SECRET / _HOST).
TEST_TURN_SECRET = "test-turn-auth-secret"
TEST_RELAY_HOST = "turn.test.example"


@pytest.fixture(autouse=True)
def _clear_keycloak_validator_cache() -> None:
    kc_jwt._validator_singleton.cache_clear()
    yield
    kc_jwt._validator_singleton.cache_clear()


@pytest.fixture(autouse=True)
def _turn_env(monkeypatch):
    monkeypatch.setenv("TURN_AUTH_SECRET", TEST_TURN_SECRET)
    monkeypatch.setenv("TURN_RELAY_HOST", TEST_RELAY_HOST)
    monkeypatch.setenv("TURN_INCLUDE_STUN", "1")
    monkeypatch.setenv("TURN_TTL_MAX_SEC", "3600")
    monkeypatch.setattr(
        api_config.settings,
        "api_key_exchange_jwt_secret",
        "test-api-key-exchange-secret-min-32-chars!!",
    )


@pytest.fixture
def event_sink() -> list:
    return []


@pytest.fixture
def app(event_sink, monkeypatch):
    monkeypatch.setattr(
        api_config.settings,
        "database_url",
        "postgresql+asyncpg://x:x@localhost:1/x",
    )
    monkeypatch.setattr(api_config.settings, "service_name", "turn-service-test")

    from turn_service.app import create_app

    return create_app(test_event_sink=event_sink, enable_db_middleware=False)


@pytest.fixture
async def http_client(app):
    import httpx
    from asgi_lifespan import LifespanManager

    async with LifespanManager(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            yield client


@pytest.fixture
def tenant_a() -> uuid.UUID:
    return uuid.UUID("aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee")


@pytest.fixture
def tenant_headers(tenant_a: uuid.UUID) -> dict[str, str]:
    return {
        "X-Tenant-ID": str(tenant_a),
        "X-Api-Key": "pk_test.turn-service",
    }


@pytest.fixture(autouse=True)
def _published_payloads_follow_wire_contracts(monkeypatch):
    """Validate actual application publications without enabling a live transport."""
    from api.infrastructure.messaging.tenant_event_publisher import NoOpTenantEventPublisher
    from controlplane_events.contracts import validate_event_envelope
    from controlplane_events.envelope import ControlPlaneEventEnvelope
    original = NoOpTenantEventPublisher.publish
    async def checked(self, **kwargs):
        validate_event_envelope(ControlPlaneEventEnvelope(service='contract-test', **kwargs))
        return await original(self, **kwargs)
    monkeypatch.setattr(NoOpTenantEventPublisher, 'publish', checked)
