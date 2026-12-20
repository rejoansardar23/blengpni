"""R08-F28: Pydantic v2 strict schemas for R42 LightRAG Multi-Hop Context Enrichment."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class GraphEdge(BaseModel):
    model_config = ConfigDict(extra='forbid')

    source: str = Field(min_length=1, max_length=128)
    relation: str = Field(min_length=1, max_length=64)
    target: str = Field(min_length=1, max_length=128)
    weight: float = Field(default=1.0, gt=0.0, le=10.0)


class LightRagQueryRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    seed_entity: str = Field(min_length=1, max_length=128)
    max_hops: int = Field(default=2, ge=1, le=3)
    edges: list[GraphEdge] = Field(min_length=1, max_length=500)
    simulate_degraded: bool = False


class LightRagQueryUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    max_hops: int = Field(default=2, ge=1, le=3)
    edges: list[GraphEdge] = Field(min_length=1, max_length=500)
    simulate_degraded: bool = False
