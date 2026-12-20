"""R08-F74: Pydantic v2 strict schemas for Embeddable White-Label Enterprise AI Widget."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class WhitelabelWidgetRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    host_origin: str = Field(min_length=4, max_length=256)
    bundle_size_kb: float = Field(default=62.5, ge=1.0, le=500.0)
    shadow_dom_isolated: bool = True
    csp_frame_ancestors_strict: bool = True
    oidc_passthrough: bool = True
    simulate_degraded: bool = False


class WhitelabelWidgetUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    bundle_size_kb: float = Field(default=58.0, ge=1.0, le=500.0)
    shadow_dom_isolated: bool = True
    csp_frame_ancestors_strict: bool = True
    oidc_passthrough: bool = True
    simulate_degraded: bool = False
