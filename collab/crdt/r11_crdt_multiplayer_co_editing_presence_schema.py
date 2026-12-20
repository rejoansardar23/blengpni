"""R08-F22: R11 CRDT Multiplayer Co-Editing & Presence strict Pydantic v2 schemas."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class CrdtDeltaOp(BaseModel):
    model_config = ConfigDict(extra='forbid')

    op_id: str = Field(..., min_length=1, max_length=64)
    client_id: str = Field(..., min_length=1, max_length=64)
    lamport_ts: int = Field(..., ge=1)
    payload_text: str = Field(..., min_length=1, max_length=4096)


class CrdtSyncRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    doc_id: str = Field(..., min_length=2, max_length=128)
    base_state_vector: dict[str, int] = Field(default_factory=dict)
    deltas: list[CrdtDeltaOp] = Field(..., min_length=1, max_length=256)
    active_editors: list[str] = Field(default_factory=list, max_length=100)
    simulate_degraded: bool = False


class CrdtSyncUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(..., ge=1)
    base_state_vector: dict[str, int] = Field(default_factory=dict)
    deltas: list[CrdtDeltaOp] = Field(..., min_length=1, max_length=256)
    active_editors: list[str] = Field(default_factory=list, max_length=100)
    simulate_degraded: bool = False
