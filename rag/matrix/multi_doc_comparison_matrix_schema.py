"""R08-F61: Pydantic v2 strict schemas for Multi-Document Comparison Matrix View."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class DocMatrixRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    matrix_name: str = Field(min_length=2, max_length=128)
    document_ids: list[str] = Field(min_length=1, max_length=100)
    schema_fields: list[str] = Field(min_length=1, max_length=50)
    elapsed_seconds: float = Field(default=14.2, ge=0.01, le=3600.0)
    citations_verified: bool = True
    simulate_degraded: bool = False


class DocMatrixUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    document_ids: list[str] = Field(min_length=1, max_length=100)
    schema_fields: list[str] = Field(min_length=1, max_length=50)
    elapsed_seconds: float = Field(default=10.0, ge=0.01, le=3600.0)
    citations_verified: bool = True
    simulate_degraded: bool = False
