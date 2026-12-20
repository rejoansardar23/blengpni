"""R08-F54: Pydantic v2 strict schemas for Ephemeral Zero-Retention Incognito Legal Rooms."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class IncognitoLegalRoomRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    room_label: str = Field(min_length=2, max_length=128)
    zero_log: bool = True
    ephemeral_transcript: str = Field(min_length=1, max_length=65536)
    ttl_seconds: int = Field(default=900, ge=60, le=3600)
    simulate_degraded: bool = False


class IncognitoLegalRoomUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    zero_log: bool = True
    ephemeral_transcript: str = Field(min_length=1, max_length=65536)
    ttl_seconds: int = Field(default=600, ge=60, le=3600)
    simulate_degraded: bool = False
