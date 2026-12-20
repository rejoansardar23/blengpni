"""R08-F60: Pydantic v2 strict schemas for Governed Knowledge-Base Freshness & Connector UI."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class KbFreshnessRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    connector_type: Literal['google_drive', 'confluence', 'sharepoint', 'notion', 'github'] = 'google_drive'
    kb_name: str = Field(min_length=2, max_length=128)
    staleness_minutes: float = Field(default=4.5, ge=0.0, le=10080.0)
    indexed_docs: int = Field(default=250, ge=0, le=10_000_000)
    source_acl_mirrored: bool = True
    simulate_degraded: bool = False


class KbFreshnessUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    staleness_minutes: float = Field(default=3.0, ge=0.0, le=10080.0)
    indexed_docs: int = Field(default=260, ge=0, le=10_000_000)
    source_acl_mirrored: bool = True
    simulate_degraded: bool = False
