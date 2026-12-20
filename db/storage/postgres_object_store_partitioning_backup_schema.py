"""R08-F17: Postgres/Object-Store Partitioning & Backup strict Pydantic v2 schemas."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class PartitionPlanRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    table_family: str = Field(..., min_length=2, max_length=64)
    time_bucket: str = Field(..., pattern=r'^\d{4}_\d{2}$')
    partition_count: int = Field(default=16, ge=1, le=256)
    retention_days: int = Field(default=90, ge=7, le=3650)
    pitr_enabled: bool = True
    estimated_p95_read_ms: float = Field(default=42.5, ge=0.1, le=10000.0)
    simulate_degraded: bool = False


class PartitionPlanUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(..., ge=1)
    retention_days: int = Field(default=90, ge=7, le=3650)
    pitr_enabled: bool = True
    estimated_p95_read_ms: float = Field(default=42.5, ge=0.1, le=10000.0)
    simulate_degraded: bool = False
