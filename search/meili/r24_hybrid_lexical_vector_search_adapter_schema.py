"""R08-F14: R24 Hybrid Lexical-Vector Search Adapter strict Pydantic v2 schemas."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class HybridSearchDoc(BaseModel):
    model_config = ConfigDict(extra='forbid')

    doc_id: str = Field(..., min_length=1, max_length=128)
    text: str = Field(..., min_length=1, max_length=2048)
    embedding: list[float] = Field(..., min_length=2, max_length=64)


class HybridSearchRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    query_text: str = Field(..., min_length=1, max_length=512)
    query_embedding: list[float] = Field(..., min_length=2, max_length=64)
    documents: list[HybridSearchDoc] = Field(..., min_length=1, max_length=64)
    rrf_k: int = Field(default=60, ge=1, le=200)
    simulate_degraded: bool = False


class HybridSearchUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(..., ge=1)
    query_text: str = Field(..., min_length=1, max_length=512)
    query_embedding: list[float] = Field(..., min_length=2, max_length=64)
    documents: list[HybridSearchDoc] = Field(..., min_length=1, max_length=64)
    rrf_k: int = Field(default=60, ge=1, le=200)
    simulate_degraded: bool = False
