"""R08-F10: R38 Unified AI Router & DLP Guardrails strict Pydantic v2 schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ModelCandidateRoute(BaseModel):
    model_config = ConfigDict(extra='forbid')

    provider: str = Field(..., min_length=1, max_length=64)
    model_id: str = Field(..., min_length=1, max_length=128)
    cost_per_1k_tokens: float = Field(..., ge=0.0, le=100.0)
    p95_latency_ms: float = Field(..., gt=0.0, le=60000.0)
    quality_score: float = Field(..., ge=0.0, le=1.0)


class AiRouterDlpRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    prompt_text: str = Field(..., min_length=1, max_length=16384)
    objective: Literal['balanced', 'lowest_cost', 'lowest_latency', 'highest_quality'] = 'balanced'
    max_cost_per_1k_tokens: float = Field(default=0.05, ge=0.0, le=100.0)
    enforce_dlp_redaction: bool = True
    candidates: list[ModelCandidateRoute] = Field(
        default_factory=lambda: [
            ModelCandidateRoute(
                provider='openai',
                model_id='gpt-4o-mini',
                cost_per_1k_tokens=0.0015,
                p95_latency_ms=420.0,
                quality_score=0.86,
            ),
            ModelCandidateRoute(
                provider='anthropic',
                model_id='claude-3-5-sonnet',
                cost_per_1k_tokens=0.015,
                p95_latency_ms=680.0,
                quality_score=0.95,
            ),
            ModelCandidateRoute(
                provider='ollama',
                model_id='llama3.2:8b',
                cost_per_1k_tokens=0.0,
                p95_latency_ms=190.0,
                quality_score=0.78,
            ),
        ],
        min_length=1,
        max_length=32,
    )
    simulate_degraded: bool = False


class AiRouterDlpUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(..., ge=1)
    objective: Literal['balanced', 'lowest_cost', 'lowest_latency', 'highest_quality'] = 'balanced'
    max_cost_per_1k_tokens: float = Field(default=0.05, ge=0.0, le=100.0)
    enforce_dlp_redaction: bool = True
    prompt_text: str = Field(..., min_length=1, max_length=16384)
    candidates: list[ModelCandidateRoute] = Field(min_length=1, max_length=32)
    simulate_degraded: bool = False
