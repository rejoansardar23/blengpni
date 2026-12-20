"""R08-F12: Typed MCP Server & Tool-Schema Contract strict Pydantic v2 schemas."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class McpToolInvocationRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    tool_name: str = Field(..., min_length=2, max_length=128)
    schema_version: str = Field(default='v1.0', min_length=2, max_length=16)
    required_capabilities: list[str] = Field(default_factory=lambda: ['tool.execute'], min_length=1, max_length=16)
    granted_capabilities: list[str] = Field(default_factory=lambda: ['tool.execute'], min_length=1, max_length=16)
    arguments: dict[str, str | int | float | bool] = Field(default_factory=dict)
    requires_hitl_approval: bool = False
    hitl_approved: bool = False
    simulate_degraded: bool = False


class McpToolInvocationUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(..., ge=1)
    required_capabilities: list[str] = Field(default_factory=lambda: ['tool.execute'], min_length=1, max_length=16)
    granted_capabilities: list[str] = Field(default_factory=lambda: ['tool.execute'], min_length=1, max_length=16)
    arguments: dict[str, str | int | float | bool] = Field(default_factory=dict)
    requires_hitl_approval: bool = False
    hitl_approved: bool = False
    simulate_degraded: bool = False
