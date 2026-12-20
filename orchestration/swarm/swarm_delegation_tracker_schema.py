"""R08-F72: Pydantic v2 strict schemas for R11 Swarm Delegation & Inline PR/Issue Tracker."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class SwarmTrackerRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    repo_slug: str = Field(min_length=3, max_length=128)
    total_steps: int = Field(ge=1, le=500)
    visible_steps: int = Field(ge=0, le=500)
    repo_acl_inherited: bool = True
    simulate_degraded: bool = False


class SwarmTrackerUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    total_steps: int = Field(ge=1, le=500)
    visible_steps: int = Field(ge=0, le=500)
    repo_acl_inherited: bool = True
    simulate_degraded: bool = False
