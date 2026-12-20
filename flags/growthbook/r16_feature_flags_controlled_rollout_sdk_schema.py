"""R08-F25: R16 Feature Flags & Controlled Rollout SDK strict Pydantic v2 schemas."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class VariantWeight(BaseModel):
    model_config = ConfigDict(extra='forbid')

    name: str = Field(..., min_length=1, max_length=64)
    weight: int = Field(..., ge=0, le=100)


class FlagEvalRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    flag_key: str = Field(..., min_length=2, max_length=128)
    subject_key: str = Field(..., min_length=1, max_length=128)
    rollout_pct: int = Field(default=100, ge=0, le=100)
    kill_switch: bool = False
    variants: list[VariantWeight] = Field(..., min_length=1, max_length=16)
    simulate_degraded: bool = False


class FlagEvalUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(..., ge=1)
    rollout_pct: int = Field(default=100, ge=0, le=100)
    kill_switch: bool = False
    variants: list[VariantWeight] = Field(..., min_length=1, max_length=16)
    simulate_degraded: bool = False
