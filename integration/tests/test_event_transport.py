"""Mocked startup contracts: dependency refresh must not change event storage."""
from unittest.mock import AsyncMock
import pytest
from controlplane_events import PostgresEventPublisher
from api.infrastructure.messaging.tenant_event_publisher import get_tenant_event_publisher
from turn_service import app as module


@pytest.mark.asyncio
@pytest.mark.parametrize("legacy_setting", [None, "retired-transport"])
async def test_postgres_transport_remains_compatible_with_existing_schema(monkeypatch, legacy_setting):
    monkeypatch.setattr(module.settings,'database_url','postgresql://fixture:fixture@localhost/fixture')
    monkeypatch.setattr(module.settings,'azure_service_bus_connection_string',legacy_setting)
    start,stop=AsyncMock(),AsyncMock()
    monkeypatch.setattr(PostgresEventPublisher,'start',start)
    monkeypatch.setattr(PostgresEventPublisher,'stop',stop)
    app=module.create_app(enable_db_middleware=False,service_name='turn')
    async with app.router.lifespan_context(app):
        publisher=get_tenant_event_publisher()
        assert type(publisher) is PostgresEventPublisher
        assert publisher._service_name=='turn'
    start.assert_awaited_once();stop.assert_awaited_once()
