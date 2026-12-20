"""R08-F79: Pydantic v2 strict schemas for Open-Weight AI Model Research & Unit Economics."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ModelEconomicsRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    tier_profile: Literal['budget', 'balanced', 'sovereign'] = 'balanced'
    monthly_tokens_per_seat_millions: float = Field(default=4.0, ge=0.1, le=500.0)
    cost_per_1m_tokens_usd: float = Field(default=0.12, ge=0.01, le=50.0)
    seat_price_usd: float = Field(default=35.0, ge=1.0, le=1000.0)
    e2ee_rooms_excluded: bool = True
    simulate_degraded: bool = False


class ModelEconomicsUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    monthly_tokens_per_seat_millions: float = Field(default=4.5, ge=0.1, le=500.0)
    cost_per_1m_tokens_usd: float = Field(default=0.10, ge=0.01, le=50.0)
    seat_price_usd: float = Field(default=65.0, ge=1.0, le=1000.0)
    e2ee_rooms_excluded: bool = True
    simulate_degraded: bool = False
