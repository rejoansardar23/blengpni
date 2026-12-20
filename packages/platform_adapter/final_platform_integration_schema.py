"""R08-F40: Pydantic v2 strict schemas for Final Platform Integration (P3 Kestrel Agentic OS)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PlatformBindingRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    platform_id: Literal['P3', 'P6', 'P8'] = 'P3'
    sdk_contract: str = Field(default='contracts.platform.sdk.p1_p8.v1', min_length=5, max_length=128)
    participating_repos: list[str] = Field(min_length=1, max_length=16)
    standalone_guarantee: bool = True
    simulate_degraded: bool = False


class PlatformBindingUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    participating_repos: list[str] = Field(min_length=1, max_length=16)
    standalone_guarantee: bool = True
    simulate_degraded: bool = False
