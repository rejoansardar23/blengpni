"""R08-F57: Pydantic v2 strict schemas for Scoped Project Memory Capsules."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class CapsuleFact(BaseModel):
    model_config = ConfigDict(extra='forbid')

    fact_id: str = Field(min_length=1, max_length=64)
    text: str = Field(min_length=1, max_length=2000)
    relevance_score: float = Field(ge=0.0, le=1.0)
    token_cost: int = Field(ge=1, le=32768)


class MemoryCapsuleRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    project_slug: str = Field(min_length=2, max_length=128)
    token_budget: int = Field(default=256, ge=1, le=131072)
    acl_bound: bool = True
    facts: list[CapsuleFact] = Field(min_length=1, max_length=200)
    simulate_degraded: bool = False


class MemoryCapsuleUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    token_budget: int = Field(default=256, ge=1, le=131072)
    acl_bound: bool = True
    facts: list[CapsuleFact] = Field(min_length=1, max_length=200)
    simulate_degraded: bool = False
