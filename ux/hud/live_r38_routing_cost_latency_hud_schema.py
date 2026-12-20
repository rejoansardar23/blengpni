"""R08-F41: Pydantic v2 strict schemas for Live R38 Routing, Cost & Latency HUD."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class RoutingHudRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    model_id: str = Field(min_length=2, max_length=128)
    route_tier: Literal['fast', 'balanced', 'reasoning'] = 'fast'
    prompt_tokens: int = Field(ge=0, le=2_000_000)
    completion_tokens: int = Field(ge=0, le=2_000_000)
    prompt_cost_per_1k: float = Field(default=0.003, ge=0.0, le=100.0)
    completion_cost_per_1k: float = Field(default=0.015, ge=0.0, le=100.0)
    prompt_sha256: str = Field(pattern=r'^[0-9a-f]{64}$')
    hud_render_ms: float = Field(default=9.5, gt=0.0, le=1000.0)
    simulate_degraded: bool = False


class RoutingHudUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    route_tier: Literal['fast', 'balanced', 'reasoning'] = 'balanced'
    prompt_tokens: int = Field(ge=0, le=2_000_000)
    completion_tokens: int = Field(ge=0, le=2_000_000)
    hud_render_ms: float = Field(default=11.0, gt=0.0, le=1000.0)
    simulate_degraded: bool = False
