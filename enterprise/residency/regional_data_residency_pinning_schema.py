"""R08-F55: Pydantic v2 strict schemas for Regional Data-Residency Workspace Pinning."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class RegionalResidencyRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    workspace_slug: str = Field(min_length=2, max_length=128)
    pinned_region: Literal['eu-central-1', 'ap-south-1', 'us-east-1'] = 'eu-central-1'
    target_shard_region: Literal['eu-central-1', 'ap-south-1', 'us-east-1'] = 'eu-central-1'
    compliance_regime: Literal['GDPR', 'DPDP', 'SOC2'] = 'GDPR'
    simulate_degraded: bool = False


class RegionalResidencyUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    pinned_region: Literal['eu-central-1', 'ap-south-1', 'us-east-1'] = 'eu-central-1'
    target_shard_region: Literal['eu-central-1', 'ap-south-1', 'us-east-1'] = 'eu-central-1'
    compliance_regime: Literal['GDPR', 'DPDP', 'SOC2'] = 'GDPR'
    simulate_degraded: bool = False
