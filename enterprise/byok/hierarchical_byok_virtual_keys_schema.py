"""R08-F52: Pydantic v2 strict schemas for Hierarchical BYOK & Virtual Department Keys."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ByokVirtualKeyRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    department: str = Field(min_length=2, max_length=128)
    provider: Literal['openai', 'anthropic', 'google', 'azure_openai'] = 'openai'
    raw_provider_key: str = Field(min_length=8, max_length=256)
    org_budget_usd: float = Field(gt=0.0, le=10_000_000.0)
    dept_budget_usd: float = Field(gt=0.0, le=10_000_000.0)
    simulate_degraded: bool = False


class ByokVirtualKeyUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    raw_provider_key: str = Field(min_length=8, max_length=256)
    org_budget_usd: float = Field(gt=0.0, le=10_000_000.0)
    dept_budget_usd: float = Field(gt=0.0, le=10_000_000.0)
    simulate_degraded: bool = False
