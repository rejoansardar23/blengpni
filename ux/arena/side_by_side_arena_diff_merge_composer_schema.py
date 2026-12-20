"""R08-F42: Pydantic v2 strict schemas for Side-by-Side Arena & Diff-Merge Composer."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class ArenaCandidate(BaseModel):
    model_config = ConfigDict(extra='forbid')

    model_id: str = Field(min_length=2, max_length=128)
    output_text: str = Field(min_length=1, max_length=16000)
    tokens_used: int = Field(ge=1, le=500_000)


class ArenaDiffMergeRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    prompt_title: str = Field(min_length=2, max_length=200)
    max_turn_tokens: int = Field(default=4000, ge=100, le=500_000)
    candidates: list[ArenaCandidate] = Field(min_length=2, max_length=4)
    winner_model_id: str = Field(min_length=2, max_length=128)
    simulate_degraded: bool = False


class ArenaDiffMergeUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    max_turn_tokens: int = Field(default=4000, ge=100, le=500_000)
    candidates: list[ArenaCandidate] = Field(min_length=2, max_length=4)
    winner_model_id: str = Field(min_length=2, max_length=128)
    simulate_degraded: bool = False
