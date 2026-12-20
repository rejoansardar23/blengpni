"""R08-F50: Pydantic v2 strict schemas for One-Click Artifact-to-R36/R01/R05 Promotion."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ArtifactPromotionRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    artifact_id: str = Field(min_length=2, max_length=128)
    target_repo: Literal['R36', 'R01', 'R05'] = 'R36'
    manifest_version: str = Field(default='1.0.0', pattern=r'^\d+\.\d+\.\d+$')
    r22_export_scope_granted: bool = True
    simulate_degraded: bool = False


class ArtifactPromotionUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    target_repo: Literal['R36', 'R01', 'R05'] = 'R01'
    manifest_version: str = Field(default='1.1.0', pattern=r'^\d+\.\d+\.\d+$')
    r22_export_scope_granted: bool = True
    simulate_degraded: bool = False
