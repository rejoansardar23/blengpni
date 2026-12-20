"""R08-F43: Pydantic v2 strict schemas for Visual R38 DLP Redaction & Override UX."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class DlpRedactionRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    prompt_text: str = Field(min_length=1, max_length=16000)
    request_override: bool = False
    override_justification: str | None = Field(default=None, max_length=500)
    simulate_degraded: bool = False


class DlpRedactionUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    request_override: bool = False
    override_justification: str | None = Field(default=None, max_length=500)
    simulate_degraded: bool = False
