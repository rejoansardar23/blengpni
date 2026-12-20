"""R08-F45: Pydantic v2 strict schemas for Inline MCP Tool-Call Approval & Arg-Edit Cards."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class McpToolApprovalRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    tool_name: str = Field(min_length=2, max_length=128)
    is_write_tool: bool = True
    original_args: dict[str, Any]
    edited_args: dict[str, Any]
    decision: Literal['approve', 'reject', 'auto_allow'] = 'approve'
    policy_auto_allow_id: str | None = Field(default=None, max_length=128)
    simulate_degraded: bool = False


class McpToolApprovalUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    edited_args: dict[str, Any]
    decision: Literal['approve', 'reject', 'auto_allow'] = 'approve'
    policy_auto_allow_id: str | None = Field(default=None, max_length=128)
    simulate_degraded: bool = False
