"""R08-F21: Pydantic v2 strict schemas for Edge Caching, Streaming & Latency Optimization."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class EdgePerfBenchmarkRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    route_key: str = Field(min_length=2, max_length=128)
    baseline_p95_ms: float = Field(gt=0.0, le=60000.0)
    optimized_p95_ms: float = Field(gt=0.0, le=60000.0)
    cache_hits: int = Field(default=0, ge=0)
    cache_misses: int = Field(default=0, ge=0)
    inflight_requests: list[str] = Field(default_factory=list, max_length=500)
    simulate_degraded: bool = False


class EdgePerfBenchmarkUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    optimized_p95_ms: float = Field(gt=0.0, le=60000.0)
    cache_hits: int = Field(default=0, ge=0)
    cache_misses: int = Field(default=0, ge=0)
    inflight_requests: list[str] = Field(default_factory=list, max_length=500)
    simulate_degraded: bool = False
