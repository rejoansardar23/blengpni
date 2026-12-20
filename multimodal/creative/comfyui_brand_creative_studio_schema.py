"""R08-F64: Pydantic v2 strict schemas for Inline R17 ComfyUI Brand-Safe Creative Studio."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class CreativeStudioRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    prompt: str = Field(min_length=2, max_length=2000)
    brand_lora_id: str = Field(min_length=2, max_length=128)
    c2pa_watermark: bool = True
    preview_latency_ms: float = Field(default=3200.0, ge=50.0, le=60000.0)
    layer_count: int = Field(default=3, ge=1, le=32)
    simulate_degraded: bool = False


class CreativeStudioUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    prompt: str = Field(min_length=2, max_length=2000)
    c2pa_watermark: bool = True
    preview_latency_ms: float = Field(default=2800.0, ge=50.0, le=60000.0)
    layer_count: int = Field(default=4, ge=1, le=32)
    simulate_degraded: bool = False
