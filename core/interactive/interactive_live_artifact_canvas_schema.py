"""R08-F04: Interactive Live Artifact Canvas strict Pydantic v2 schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ArtifactCanvasRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    title: str = Field(..., min_length=2, max_length=160)
    artifact_type: Literal['html', 'svg', 'mermaid', 'markdown', 'react'] = 'html'
    source_document: str = Field(..., min_length=1, max_length=16384)
    extraction_schema: list[str] = Field(
        default_factory=lambda: ['heading', 'code_block', 'metric'],
        min_length=1,
        max_length=32,
    )
    simulate_degraded: bool = False


class ArtifactCanvasUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(..., ge=1)
    title: str = Field(..., min_length=2, max_length=160)
    source_document: str = Field(..., min_length=1, max_length=16384)
    extraction_schema: list[str] = Field(..., min_length=1, max_length=32)
    simulate_degraded: bool = False
