from uuid import uuid4
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from starlette.requests import Request
from turn_service import transport


async def test_validate_tenant_and_purpose(monkeypatch):
    tenant = uuid4()
    request = Request({"type": "http", "headers": [(b"x-api-key", b"prefix.fixture")]})
    monkeypatch.setenv("API_KEYS_INTERNAL_TOKEN", "fixture")
    reply = dict(valid=True, tenant_id=str(tenant), purpose="renter", scopes=[],
                 scope_kind="organization", organization_id=str(uuid4()), key_id=str(uuid4()))
    send = AsyncMock(return_value=reply)
    monkeypatch.setattr(transport, "post", send)
    await transport.validate_key(request, tenant)
    assert send.await_args.args[-1] == {"tenant_id": str(tenant), "api_key": "prefix.fixture"}
    for change in (dict(valid=False), dict(tenant_id=str(uuid4())), dict(purpose="service"),
                   dict(scope_kind="network"), dict(organization_id=None), dict(key_id=None)):
        send.return_value = reply | change
        with pytest.raises(HTTPException) as error:
            await transport.validate_key(request, tenant)
        assert error.value.status_code == 401


@pytest.mark.parametrize("committed", [True, False])
async def test_events_receipt(monkeypatch, committed):
    monkeypatch.setenv("TURN_EVENTS_TOKEN", "fixture")

    async def send(url, path, headers, body):
        assert path == "/events"
        assert body["event_id"] == headers["Idempotency-Key"]
        assert body["envelope"]["service"] == "turn"
        return dict(committed=committed, event_id=body["event_id"])

    monkeypatch.setattr(transport, "post", send)
    call = transport.publish(tenant_id=uuid4(), event_type="turn.allocate.v1", payload={})
    if committed:
        await call
    else:
        with pytest.raises(HTTPException):
            await call
