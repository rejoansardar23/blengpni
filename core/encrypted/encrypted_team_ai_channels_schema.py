"""R08-F03: Encrypted Team AI Channels strict Pydantic v2 schemas."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class ChannelDeltaEvent(BaseModel):
    model_config = ConfigDict(extra='forbid')

    event_id: str = Field(..., min_length=1, max_length=128)
    sender_id: str = Field(..., min_length=1, max_length=128)
    lamport_ts: int = Field(..., ge=0)
    vector_clock: dict[str, int] = Field(default_factory=dict)
    ciphertext_body: str = Field(..., min_length=1, max_length=4096)


class EncryptedChannelRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    channel_name: str = Field(..., min_length=2, max_length=128)
    deltas: list[ChannelDeltaEvent] = Field(..., min_length=1, max_length=128)
    compaction_threshold: int = Field(default=16, ge=1, le=256)
    simulate_degraded: bool = False


class EncryptedChannelUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(..., ge=1)
    deltas: list[ChannelDeltaEvent] = Field(..., min_length=1, max_length=128)
    compaction_threshold: int = Field(default=16, ge=1, le=256)
    simulate_degraded: bool = False
