"""R08-F65: Pydantic v2 strict schemas for Live Screen-Share & Camera Multimodal Co-Pilot."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class VisionCopilotRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    capture_source: Literal['screen_share', 'camera'] = 'screen_share'
    fps: float = Field(default=1.0, gt=0.0, le=5.0)
    diff_frames_enabled: bool = True
    recording_border_opt_in: bool = True
    frame_to_answer_ms: float = Field(default=780.0, ge=50.0, le=10000.0)
    simulate_degraded: bool = False


class VisionCopilotUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    fps: float = Field(default=1.0, gt=0.0, le=5.0)
    diff_frames_enabled: bool = True
    recording_border_opt_in: bool = True
    frame_to_answer_ms: float = Field(default=690.0, ge=50.0, le=10000.0)
    simulate_degraded: bool = False
