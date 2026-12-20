"""R08-F23: Pydantic v2 strict schemas for R37 Embedded Analytics & Executive Dashboards."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class BiEmbedRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    dashboard_id: str = Field(min_length=2, max_length=128)
    ttl_seconds: int = Field(default=300, ge=30, le=900)
    rls_filters: dict[str, str] = Field(default_factory=dict)
    widget_ids: list[str] = Field(min_length=1, max_length=32)
    simulate_degraded: bool = False


class BiEmbedUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    ttl_seconds: int = Field(default=300, ge=30, le=900)
    rls_filters: dict[str, str] = Field(default_factory=dict)
    widget_ids: list[str] = Field(min_length=1, max_length=32)
    simulate_degraded: bool = False
