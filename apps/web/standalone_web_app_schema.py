"""R08-F38: Pydantic v2 strict schemas for Standalone Web Application."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class WebWorkspaceBootstrapRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    workspace_slug: str = Field(min_length=2, max_length=64)
    enabled_routes: list[str] = Field(min_length=1, max_length=16)
    wcag_contrast_ratio: float = Field(default=7.0, ge=1.0, le=21.0)
    enforce_wcag_aa: bool = True
    standalone_independent: bool = True
    simulate_degraded: bool = False


class WebWorkspaceBootstrapUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    enabled_routes: list[str] = Field(min_length=1, max_length=16)
    wcag_contrast_ratio: float = Field(default=7.0, ge=1.0, le=21.0)
    enforce_wcag_aa: bool = True
    standalone_independent: bool = True
    simulate_degraded: bool = False
