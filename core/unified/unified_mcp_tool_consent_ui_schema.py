"""R08-F06: Unified MCP Tool Consent UI strict Pydantic v2 schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class McpConsentCandidate(BaseModel):
    model_config = ConfigDict(extra='forbid')

    tool_id: str = Field(..., min_length=1, max_length=128)
    server_id: str = Field(..., min_length=1, max_length=128)
    risk_tier: Literal['low', 'medium', 'high', 'critical'] = 'medium'
    lexical_rank: int = Field(..., ge=1, le=1000)
    semantic_rank: int = Field(..., ge=1, le=1000)
    allowed_roles: list[str] = Field(default_factory=lambda: ['member', 'admin'], min_length=1, max_length=16)


class McpConsentQueryRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    query_text: str = Field(..., min_length=1, max_length=512)
    principal_role: str = Field(default='member', min_length=1, max_length=32)
    max_risk_tier: Literal['low', 'medium', 'high', 'critical'] = 'high'
    candidates: list[McpConsentCandidate] = Field(..., min_length=1, max_length=64)
    rrf_k: int = Field(default=60, ge=1, le=200)
    simulate_degraded: bool = False


class McpConsentQueryUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(..., ge=1)
    principal_role: str = Field(default='member', min_length=1, max_length=32)
    max_risk_tier: Literal['low', 'medium', 'high', 'critical'] = 'high'
    candidates: list[McpConsentCandidate] = Field(..., min_length=1, max_length=64)
    rrf_k: int = Field(default=60, ge=1, le=200)
    simulate_degraded: bool = False
