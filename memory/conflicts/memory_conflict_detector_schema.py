"""R08-F58: Pydantic v2 strict schemas for Memory Conflict Detector & Provenance Citations."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class MemoryConflictRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    claim_a: str = Field(min_length=2, max_length=2000)
    claim_b: str = Field(min_length=2, max_length=2000)
    contradiction_score: float = Field(ge=0.0, le=1.0)
    threshold: float = Field(default=0.75, ge=0.1, le=1.0)
    source_thread_id: str = Field(default='', max_length=128)
    simulate_degraded: bool = False


class MemoryConflictUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    contradiction_score: float = Field(ge=0.0, le=1.0)
    threshold: float = Field(default=0.75, ge=0.1, le=1.0)
    source_thread_id: str = Field(default='', max_length=128)
    simulate_degraded: bool = False
