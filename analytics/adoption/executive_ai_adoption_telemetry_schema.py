"""R08-F68: Pydantic v2 strict schemas for Executive AI Adoption & Time-Saved Telemetry UI."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class ExecAdoptionRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    org_unit: str = Field(min_length=2, max_length=128)
    cohort_size: int = Field(ge=1, le=1000000)
    active_users: int = Field(ge=0, le=1000000)
    tasks_completed: int = Field(ge=0, le=10000000)
    avg_minutes_saved_per_task: float = Field(default=12.5, ge=0.0, le=480.0)
    hourly_rate_usd: float = Field(default=85.0, ge=1.0, le=2000.0)
    simulate_degraded: bool = False


class ExecAdoptionUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    cohort_size: int = Field(ge=1, le=1000000)
    active_users: int = Field(ge=0, le=1000000)
    tasks_completed: int = Field(ge=0, le=10000000)
    avg_minutes_saved_per_task: float = Field(default=14.0, ge=0.0, le=480.0)
    hourly_rate_usd: float = Field(default=85.0, ge=1.0, le=2000.0)
    simulate_degraded: bool = False
