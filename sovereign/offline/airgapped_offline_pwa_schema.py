"""R08-F75: Pydantic v2 strict schemas for Sovereign Air-Gapped Offline PWA & Local Cache."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class OfflinePwaRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    enclave_id: str = Field(min_length=2, max_length=128)
    local_runtime: Literal['ollama', 'vllm', 'llamacpp'] = 'ollama'
    external_calls_count: int = Field(default=0, ge=0, le=10000)
    offline_search_ready: bool = True
    crdt_reconnect_merge: bool = True
    simulate_degraded: bool = False


class OfflinePwaUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    local_runtime: Literal['ollama', 'vllm', 'llamacpp'] = 'vllm'
    external_calls_count: int = Field(default=0, ge=0, le=10000)
    offline_search_ready: bool = True
    crdt_reconnect_merge: bool = True
    simulate_degraded: bool = False
