"""R08-F80: Pydantic v2 strict schemas for Autonomous Natural-Language AI Execution."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class AutonomousExecRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    nl_command: str = Field(min_length=4, max_length=2048)
    estimated_duration_sec: int = Field(default=120, ge=1, le=86400)
    mutates_state: bool = True
    routed_via_r38_only: bool = True
    hitl_approval_token: str | None = Field(default=None, max_length=256)
    simulate_degraded: bool = False


class AutonomousExecUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    estimated_duration_sec: int = Field(default=45, ge=1, le=86400)
    mutates_state: bool = False
    routed_via_r38_only: bool = True
    hitl_approval_token: str | None = Field(default=None, max_length=256)
    simulate_degraded: bool = False
