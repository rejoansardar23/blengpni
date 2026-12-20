"""R08-F02: Standalone E2EE Crypto SDK WASM/PyO3 strict Pydantic v2 schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class CryptoSdkStreamRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    runtime_target: Literal['wasm', 'pyo3'] = 'wasm'
    chunks: list[str] = Field(..., min_length=1, max_length=64)
    max_concurrency: int = Field(default=4, ge=1, le=32)
    aad_context: str = Field(default='kestrel-e2ee-stream', min_length=1, max_length=512)
    simulate_degraded: bool = False


class CryptoSdkStreamUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(..., ge=1)
    chunks: list[str] = Field(..., min_length=1, max_length=64)
    max_concurrency: int = Field(default=4, ge=1, le=32)
    aad_context: str = Field(default='kestrel-e2ee-stream', min_length=1, max_length=512)
    simulate_degraded: bool = False
