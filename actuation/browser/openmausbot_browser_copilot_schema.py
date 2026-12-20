"""R08-F73: Pydantic v2 strict schemas for R15 OpenMausBot Live Browser-Pane Co-Pilot."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class BrowserCopilotRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    portal_domain: str = Field(min_length=3, max_length=128)
    takeover_rtt_ms: float = Field(default=68.0, ge=1.0, le=10000.0)
    zero_plaintext_2fa: bool = True
    durable_resume_enabled: bool = True
    simulate_degraded: bool = False


class BrowserCopilotUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    takeover_rtt_ms: float = Field(default=55.0, ge=1.0, le=10000.0)
    zero_plaintext_2fa: bool = True
    durable_resume_enabled: bool = True
    simulate_degraded: bool = False
