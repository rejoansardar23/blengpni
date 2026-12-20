"""R08-F63: Pydantic v2 strict schemas for Low-Latency Duplex Voice Mode (R10 + R02)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class DuplexVoiceRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    session_label: str = Field(min_length=2, max_length=128)
    vad_mode: Literal['local_r10', 'server_vad'] = 'local_r10'
    aec_enabled: bool = True
    voice_to_voice_ms: float = Field(default=420.0, ge=50.0, le=5000.0)
    zero_cloud_asr: bool = True
    simulate_degraded: bool = False


class DuplexVoiceUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    aec_enabled: bool = True
    voice_to_voice_ms: float = Field(default=390.0, ge=50.0, le=5000.0)
    zero_cloud_asr: bool = True
    simulate_degraded: bool = False
