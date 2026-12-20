"""R08-F32: Pydantic v2 strict schemas for Sandboxed Plugin & Marketplace Hook Runtime."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class PluginRuntimeRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    plugin_id: str = Field(min_length=2, max_length=128)
    hook_event: str = Field(min_length=2, max_length=128)
    requested_capabilities: list[str] = Field(min_length=1, max_length=32)
    memory_limit_mb: int = Field(default=64, ge=16, le=512)
    simulate_degraded: bool = False


class PluginRuntimeUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    requested_capabilities: list[str] = Field(min_length=1, max_length=32)
    memory_limit_mb: int = Field(default=64, ge=16, le=512)
    simulate_degraded: bool = False
