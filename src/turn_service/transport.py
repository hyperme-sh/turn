"""Tenant-bound Plane validation and committed Events deliveries."""
import os
from datetime import UTC, datetime
from uuid import uuid4

import httpx
from fastapi import HTTPException


def setting(name):
    value = os.getenv(name, "").strip()
    if not value:
        raise HTTPException(503, "Allocation authority unavailable")
    return value


async def post(url, path, headers, body):
    try:
        async with httpx.AsyncClient(timeout=5, trust_env=False) as client:
            result = await client.post(setting(url).rstrip("/") + path, headers=headers, json=body)
            result.raise_for_status()
            data = result.json()
            if isinstance(data, dict):
                return data
    except (httpx.HTTPError, ValueError):
        pass
    raise HTTPException(503, "Allocation authority unavailable")


async def validate_key(request, tenant):
    from turn_service.auth import product_key
    key = product_key(request)
    if not 8 <= len(key) <= 256:
        raise HTTPException(401, "Product API key required")
    result = await post(
        "HYPERMESH_PLANE_URL", "/api/v1/internal/validate",
        {"X-Internal-Token": setting("API_KEYS_INTERNAL_TOKEN"), "X-Tenant-ID": str(tenant)},
        {"api_key": key, "tenant_id": str(tenant)},
    )
    if (result.get("valid") is not True or result.get("tenant_id") != str(tenant)
            or result.get("purpose") != "renter" or result.get("scope_kind") != "organization"
            or not result.get("organization_id") or not result.get("key_id")):
        raise HTTPException(401, "Organization product key required")


async def publish(*, tenant_id, event_type, payload):
    event_id = str(uuid4())
    result = await post(
        "EVENTS_URL", "/events",
        {"Authorization": "Bearer " + setting("TURN_EVENTS_TOKEN"), "Idempotency-Key": event_id},
        {"event_id": event_id, "envelope": {
            "service": "turn", "tenant_id": str(tenant_id), "event_type": event_type,
            "occurred_at": datetime.now(UTC).isoformat(), "payload": payload,
        }},
    )
    if result.get("committed") is not True or result.get("event_id") != event_id:
        raise HTTPException(503, "Allocation event unavailable")
