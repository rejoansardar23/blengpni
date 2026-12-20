"""R08-F20: Stripe/Usage Metering & Self-Serve Billing strict Pydantic v2 schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class UsageMeterItem(BaseModel):
    model_config = ConfigDict(extra='forbid')

    meter_name: str = Field(..., min_length=1, max_length=64)
    units: int = Field(..., ge=0)
    included_units: int = Field(default=0, ge=0)
    unit_price_usd: float = Field(..., ge=0.0, le=10000.0)


class BillingEntitlementRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    plan_tier: Literal['free', 'pro', 'enterprise']
    billing_period: str = Field(..., pattern=r'^\d{4}-\d{2}$')
    hard_cap_usd: float = Field(default=500.0, ge=0.0, le=1000000.0)
    meters: list[UsageMeterItem] = Field(..., min_length=1, max_length=64)
    simulate_degraded: bool = False


class BillingEntitlementUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(..., ge=1)
    plan_tier: Literal['free', 'pro', 'enterprise']
    hard_cap_usd: float = Field(default=500.0, ge=0.0, le=1000000.0)
    meters: list[UsageMeterItem] = Field(..., min_length=1, max_length=64)
    simulate_degraded: bool = False
