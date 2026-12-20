"""R08-F47: Pydantic v2 strict schemas for Sandboxed Interactive Artifact Canvas v2."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class ArtifactCanvasRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    artifact_title: str = Field(min_length=2, max_length=200)
    sandbox_flags: list[str] = Field(min_length=1, max_length=16)
    zero_egress: bool = True
    connect_src_hosts: list[str] = Field(default_factory=list, max_length=16)
    preview_boot_ms: float = Field(default=185.0, gt=0.0, le=5000.0)
    simulate_degraded: bool = False


class ArtifactCanvasUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    sandbox_flags: list[str] = Field(min_length=1, max_length=16)
    zero_egress: bool = True
    connect_src_hosts: list[str] = Field(default_factory=list, max_length=16)
    preview_boot_ms: float = Field(default=140.0, gt=0.0, le=5000.0)
    simulate_degraded: bool = False
