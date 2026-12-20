"""R08-F49: Pydantic v2 strict schemas for Live SQL/CSV/DuckDB-WASM Data-Table Canvas."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class DuckdbCanvasRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    dataset_name: str = Field(min_length=2, max_length=128)
    csv_sample: str = Field(min_length=3, max_length=65536)
    sql_query: str = Field(min_length=6, max_length=2000)
    dataset_mb: float = Field(default=5.0, gt=0.0, le=5000.0)
    pivot_latency_ms: float = Field(default=48.0, gt=0.0, le=5000.0)
    simulate_degraded: bool = False


class DuckdbCanvasUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    sql_query: str = Field(min_length=6, max_length=2000)
    dataset_mb: float = Field(default=5.0, gt=0.0, le=5000.0)
    pivot_latency_ms: float = Field(default=45.0, gt=0.0, le=5000.0)
    simulate_degraded: bool = False
