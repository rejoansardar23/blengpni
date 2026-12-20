"""R08-F77: Pydantic v2 strict schemas for Custom Enterprise Branded Assistants (GPTs v2)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class CustomAssistantRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    assistant_slug: str = Field(min_length=2, max_length=128)
    creation_time_sec: float = Field(default=95.0, ge=1.0, le=3600.0)
    dlp_enabled: bool = True
    citation_mandatory: bool = True
    owner_expiry_days: int = Field(default=90, ge=7, le=365)
    simulate_degraded: bool = False


class CustomAssistantUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    creation_time_sec: float = Field(default=72.0, ge=1.0, le=3600.0)
    dlp_enabled: bool = True
    citation_mandatory: bool = True
    owner_expiry_days: int = Field(default=120, ge=7, le=365)
    simulate_degraded: bool = False
