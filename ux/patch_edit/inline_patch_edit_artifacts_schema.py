"""R08-F48: Pydantic v2 strict schemas for Inline Patch-Edit & Commenting on Artifacts."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class ArtifactPatchEditRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    artifact_id: str = Field(min_length=2, max_length=128)
    source_text: str = Field(min_length=1, max_length=65536)
    start_line: int = Field(ge=1)
    end_line: int = Field(ge=1)
    replacement_text: str = Field(max_length=16384)
    comment: str | None = Field(default=None, max_length=500)
    simulate_degraded: bool = False


class ArtifactPatchEditUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    start_line: int = Field(ge=1)
    end_line: int = Field(ge=1)
    replacement_text: str = Field(max_length=16384)
    comment: str | None = Field(default=None, max_length=500)
    simulate_degraded: bool = False
