"""R08-F78: Pydantic v2 strict schemas for Proactive Context-Aware Workspace Digest Rail."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class DigestRailRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    workspace_slug: str = Field(min_length=2, max_length=128)
    daily_click_rate_pct: float = Field(default=44.5, ge=0.0, le=100.0)
    user_acl_only: bool = True
    adaptive_mute_enabled: bool = True
    simulate_degraded: bool = False


class DigestRailUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    daily_click_rate_pct: float = Field(default=51.0, ge=0.0, le=100.0)
    user_acl_only: bool = True
    adaptive_mute_enabled: bool = True
    simulate_degraded: bool = False
