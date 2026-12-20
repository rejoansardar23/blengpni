"""R08-F15: Automated Contract, Load & Regression CI Suite strict Pydantic v2 schemas."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class CiContractCheck(BaseModel):
    model_config = ConfigDict(extra='forbid')

    contract_id: str = Field(..., min_length=2, max_length=64)
    baseline_schema_hash: str = Field(..., min_length=8, max_length=64)
    candidate_schema_hash: str = Field(..., min_length=8, max_length=64)
    p95_latency_ms: float = Field(..., ge=0.0, le=60000.0)
    p95_budget_ms: float = Field(..., gt=0.0, le=60000.0)
    idor_fuzz_cases: int = Field(default=10, ge=1, le=10000)
    idor_failures: int = Field(default=0, ge=0, le=10000)


class CiQualitySnapshotRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    pipeline_id: str = Field(..., min_length=2, max_length=128)
    runtime_minutes: float = Field(default=3.5, gt=0.0, le=60.0)
    checks: list[CiContractCheck] = Field(..., min_length=1, max_length=64)
    simulate_degraded: bool = False


class CiQualitySnapshotUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(..., ge=1)
    runtime_minutes: float = Field(default=3.5, gt=0.0, le=60.0)
    checks: list[CiContractCheck] = Field(..., min_length=1, max_length=64)
    simulate_degraded: bool = False
