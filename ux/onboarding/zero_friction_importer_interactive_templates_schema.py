"""R08-F19: Zero-Friction Importer & Interactive Templates strict Pydantic v2 schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

SourceFormat = Literal['chatgpt_export', 'claude_export', 'markdown_bundle', 'json_prompts']
OnboardingStage = Literal['welcome', 'source_select', 'preview', 'imported', 'completed']


class ImportItem(BaseModel):
    model_config = ConfigDict(extra='forbid')

    external_id: str = Field(..., min_length=1, max_length=128)
    title: str = Field(..., min_length=1, max_length=256)


class OnboardingImportRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    workspace_name: str = Field(..., min_length=2, max_length=128)
    source_format: SourceFormat
    current_stage: OnboardingStage = 'welcome'
    target_stage: OnboardingStage = 'source_select'
    template_ids: list[str] = Field(default_factory=list, max_length=32)
    items: list[ImportItem] = Field(default_factory=list, max_length=500)
    simulate_degraded: bool = False


class OnboardingImportUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(..., ge=1)
    current_stage: OnboardingStage
    target_stage: OnboardingStage
    template_ids: list[str] = Field(default_factory=list, max_length=32)
    items: list[ImportItem] = Field(default_factory=list, max_length=500)
    simulate_degraded: bool = False
