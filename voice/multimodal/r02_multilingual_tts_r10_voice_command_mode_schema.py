"""R08-F29: Pydantic v2 strict schemas for R02 Multilingual TTS & R10 Voice Command Mode."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class VadFrame(BaseModel):
    model_config = ConfigDict(extra='forbid')

    frame_index: int = Field(ge=0)
    rms_energy: float = Field(ge=0.0, le=1.0)


class VoiceTtsRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    language_code: str = Field(default='en-US', pattern=r'^[a-z]{2}(-[A-Z]{2})?$')
    codec: Literal['opus', 'pcm_16k'] = 'opus'
    text_prompt: str = Field(min_length=1, max_length=4096)
    vad_threshold: float = Field(default=0.35, ge=0.05, le=0.95)
    vad_frames: list[VadFrame] = Field(default_factory=list, max_length=500)
    chunk_char_size: int = Field(default=32, ge=8, le=256)
    simulate_degraded: bool = False


class VoiceTtsUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    codec: Literal['opus', 'pcm_16k'] = 'opus'
    text_prompt: str = Field(min_length=1, max_length=4096)
    vad_threshold: float = Field(default=0.35, ge=0.05, le=0.95)
    vad_frames: list[VadFrame] = Field(default_factory=list, max_length=500)
    simulate_degraded: bool = False
