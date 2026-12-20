"""R08-F70: Pydantic v2 strict schemas for Live Multiplayer Shared Threads (R11 CRDT)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class MultiplayerThreadRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    room_id: str = Field(min_length=2, max_length=128)
    participant_ids: list[str] = Field(min_length=1, max_length=100)
    crdt_sync_ms: float = Field(default=22.0, ge=0.1, le=5000.0)
    turn_lock_queue_depth: int = Field(default=1, ge=0, le=50)
    r22_invite_verified: bool = True
    simulate_degraded: bool = False


class MultiplayerThreadUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    participant_ids: list[str] = Field(min_length=1, max_length=100)
    crdt_sync_ms: float = Field(default=19.0, ge=0.1, le=5000.0)
    turn_lock_queue_depth: int = Field(default=2, ge=0, le=50)
    r22_invite_verified: bool = True
    simulate_degraded: bool = False
