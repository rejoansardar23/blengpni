"""R08-F08: Air-Gapped Sovereign AI Bundle strict Pydantic v2 schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class SovereignBundleRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    bundle_name: str = Field(..., min_length=2, max_length=128)
    abi_version: Literal['v1.0', 'v1.1', 'v2.0'] = 'v1.0'
    cpu_quota_millicores: int = Field(default=1000, ge=100, le=32000)
    memory_quota_mb: int = Field(default=1024, ge=128, le=65536)
    capabilities: list[str] = Field(
        default_factory=lambda: ['inference.local', 'vault.read'],
        min_length=1,
        max_length=32,
    )
    egress_allowed: bool = False
    simulate_degraded: bool = False


class SovereignBundleUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(..., ge=1)
    abi_version: Literal['v1.0', 'v1.1', 'v2.0'] = 'v1.0'
    cpu_quota_millicores: int = Field(..., ge=100, le=32000)
    memory_quota_mb: int = Field(..., ge=128, le=65536)
    capabilities: list[str] = Field(..., min_length=1, max_length=32)
    egress_allowed: bool = False
    simulate_degraded: bool = False
