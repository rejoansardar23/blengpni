"""R08-F67: Pydantic v2 strict schemas for Governed Prompt Library, Versioning & R16 Eval UI."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PromptLibraryRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    prompt_slug: str = Field(min_length=2, max_length=128)
    semver: str = Field(min_length=3, max_length=32)
    publish_scope: Literal['personal', 'team', 'org'] = 'team'
    eval_pass_rate: float = Field(default=0.92, ge=0.0, le=1.0)
    approval_signed: bool = True
    simulate_degraded: bool = False


class PromptLibraryUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    semver: str = Field(min_length=3, max_length=32)
    publish_scope: Literal['personal', 'team', 'org'] = 'team'
    eval_pass_rate: float = Field(default=0.95, ge=0.0, le=1.0)
    approval_signed: bool = True
    simulate_degraded: bool = False
