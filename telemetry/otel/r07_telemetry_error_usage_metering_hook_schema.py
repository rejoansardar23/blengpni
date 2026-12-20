"""R08-F11: R07 Telemetry, Error & Usage Metering Hook strict Pydantic v2 schemas."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class TelemetrySpanSample(BaseModel):
    model_config = ConfigDict(extra='forbid')

    trace_id: str = Field(..., min_length=4, max_length=64)
    operation: str = Field(..., min_length=1, max_length=128)
    latency_ms: float = Field(..., ge=0.0, le=120000.0)
    is_error: bool = False
    cost_usd: float = Field(default=0.0, ge=0.0, le=1000.0)


class TelemetryWindowRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    window_label: str = Field(..., min_length=2, max_length=64)
    head_sample_rate: float = Field(default=0.1, ge=0.0, le=1.0)
    high_latency_threshold_ms: float = Field(default=500.0, gt=0.0, le=60000.0)
    cost_anomaly_threshold_usd: float = Field(default=1.0, gt=0.0, le=1000.0)
    spans: list[TelemetrySpanSample] = Field(..., min_length=1, max_length=128)
    simulate_degraded: bool = False


class TelemetryWindowUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(..., ge=1)
    head_sample_rate: float = Field(default=0.1, ge=0.0, le=1.0)
    high_latency_threshold_ms: float = Field(default=500.0, gt=0.0, le=60000.0)
    cost_anomaly_threshold_usd: float = Field(default=1.0, gt=0.0, le=1000.0)
    spans: list[TelemetrySpanSample] = Field(..., min_length=1, max_length=128)
    simulate_degraded: bool = False
