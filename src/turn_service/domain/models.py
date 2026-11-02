"""Allocate request/response. JSON names match the URI contract exactly."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class AllocateRequest(BaseModel):
    """POST /api/v1/turn/allocate body."""

    model_config = ConfigDict(populate_by_name=True)

    ttl_sec: int = Field(..., ge=1, validation_alias="ttlSec", serialization_alias="ttlSec")
    client_hint: str | None = Field(
        default=None,
        max_length=128,
        validation_alias="clientHint",
        serialization_alias="clientHint",
    )


class IceServer(BaseModel):
    """One RTCIceServer. TURN entries include username + credential."""

    model_config = ConfigDict(populate_by_name=True)

    urls: list[str] = Field(..., min_length=1)
    username: str | None = None
    credential: str | None = None


class AllocateResponse(BaseModel):
    """Time-limited ICE servers. expiresAt matches username expiry unix."""

    model_config = ConfigDict(populate_by_name=True)

    ice_servers: list[IceServer] = Field(
        ...,
        min_length=1,
        validation_alias="iceServers",
        serialization_alias="iceServers",
    )
    expires_at: datetime = Field(
        ...,
        validation_alias="expiresAt",
        serialization_alias="expiresAt",
    )
