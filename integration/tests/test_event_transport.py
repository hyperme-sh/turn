"""Mocked startup contracts: dependency refresh must not change event storage."""
from unittest.mock import AsyncMock
import pytest
from controlplane_events import PostgresEventPublisher
from controlplane_events.publisher import OwnedOutboxPublisher
from api.infrastructure.messaging.tenant_event_publisher import get_tenant_event_publisher
from turn_service import app as module


@pytest.mark.asyncio
async def test_postgres_transport_remains_compatible_with_existing_schema(monkeypatch):
    monkeypatch.setattr(module.settings,'database_url','postgresql://fixture:fixture@localhost/fixture')
    monkeypatch.setattr(module.settings,'azure_service_bus_connection_string',None)
    start,stop=AsyncMock(),AsyncMock()
    monkeypatch.setattr(PostgresEventPublisher,'start',start)
    monkeypatch.setattr(PostgresEventPublisher,'stop',stop)
    installer=AsyncMock(side_effect=AssertionError('Implicit transport migration'))
    monkeypatch.setattr(module,'install_tenant_event_publisher',installer)
    app=module.create_app(enable_db_middleware=False,service_name='turn')
    async with app.router.lifespan_context(app):
        publisher=get_tenant_event_publisher()
        assert type(publisher) is PostgresEventPublisher
        assert not isinstance(publisher,OwnedOutboxPublisher)
        assert publisher._service_name=='turn'
    start.assert_awaited_once();stop.assert_awaited_once();installer.assert_not_called()


@pytest.mark.asyncio
async def test_explicit_service_bus_configuration_keeps_its_existing_installer(monkeypatch):
    monkeypatch.setattr(module.settings,'azure_service_bus_connection_string','fixture-configured')
    installer=AsyncMock()
    monkeypatch.setattr(module,'install_tenant_event_publisher',installer)
    app=module.create_app(enable_db_middleware=False,service_name='turn')
    async with app.router.lifespan_context(app):pass
    installer.assert_awaited_once_with(service_name='turn')
