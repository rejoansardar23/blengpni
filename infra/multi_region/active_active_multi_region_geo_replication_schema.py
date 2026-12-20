"""R08-F36: Pydantic v2 strict schemas for Active-Active Multi-Region Geo-Replication."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

RegionId = Literal['us-east-1', 'eu-central-1', 'ap-south-1', 'ap-northeast-1']


class GeoReplicationRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    home_region: RegionId = 'eu-central-1'
    replica_regions: list[RegionId] = Field(min_length=1, max_length=4)
    residency_locked: bool = True
    edge_ttfb_ms: float = Field(default=42.0, gt=0.0, le=2000.0)
    simulate_degraded: bool = False


class GeoReplicationUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    replica_regions: list[RegionId] = Field(min_length=1, max_length=4)
    residency_locked: bool = True
    edge_ttfb_ms: float = Field(default=42.0, gt=0.0, le=2000.0)
    simulate_degraded: bool = False
