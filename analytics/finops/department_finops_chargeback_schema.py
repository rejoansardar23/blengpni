"""R08-F66: Pydantic v2 strict schemas for Department FinOps Chargeback & Quota Console."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class FinopsChargebackRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    department: str = Field(min_length=2, max_length=128)
    quota_usd: float = Field(gt=0.0, le=100_000_000.0)
    spent_usd: float = Field(ge=0.0, le=100_000_000.0)
    total_tokens: int = Field(ge=0, le=10**12)
    reconciled_tokens: int = Field(ge=0, le=10**12)
    simulate_degraded: bool = False


class FinopsChargebackUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    quota_usd: float = Field(gt=0.0, le=100_000_000.0)
    spent_usd: float = Field(ge=0.0, le=100_000_000.0)
    total_tokens: int = Field(ge=0, le=10**12)
    reconciled_tokens: int = Field(ge=0, le=10**12)
    simulate_degraded: bool = False
