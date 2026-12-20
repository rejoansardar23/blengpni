"""R08-F76: Pydantic v2 strict schemas for Cross-Workspace Universal Cmd+K Semantic Search."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class CmdkSearchRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    query_text: str = Field(min_length=2, max_length=512)
    p95_search_ms: float = Field(default=82.0, ge=1.0, le=10000.0)
    r22_acl_enforced: bool = True
    outbox_lag_ms: float = Field(default=45.0, ge=0.0, le=60000.0)
    simulate_degraded: bool = False


class CmdkSearchUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    p95_search_ms: float = Field(default=64.0, ge=1.0, le=10000.0)
    r22_acl_enforced: bool = True
    outbox_lag_ms: float = Field(default=30.0, ge=0.0, le=60000.0)
    simulate_degraded: bool = False
