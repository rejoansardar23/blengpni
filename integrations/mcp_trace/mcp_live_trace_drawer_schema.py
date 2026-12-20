"""R08-F46: Pydantic v2 strict schemas for MCP Live Trace Drawer & Payload Replay."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class McpTraceReplayRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    traceparent: str = Field(pattern=r'^00-[0-9a-f]{32}-[0-9a-f]{16}-[0-9a-f]{2}$')
    tool_name: str = Field(min_length=2, max_length=128)
    request_payload: dict[str, Any]
    payload_bytes: int = Field(default=1024, ge=1, le=50_000_000)
    simulate_degraded: bool = False


class McpTraceReplayUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    request_payload: dict[str, Any]
    payload_bytes: int = Field(default=1024, ge=1, le=50_000_000)
    simulate_degraded: bool = False
