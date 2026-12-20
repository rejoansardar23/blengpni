"""R08-F44: Pydantic v2 strict schemas for Zero-Code MCP Server Catalog & OAuth Broker UI."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class McpOAuthBrokerRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    server_slug: str = Field(min_length=2, max_length=64)
    oauth_provider: str = Field(min_length=2, max_length=64)
    scopes: list[str] = Field(min_length=1, max_length=32)
    oauth_access_token: str = Field(min_length=12, max_length=512)
    connect_duration_seconds: float = Field(default=14.0, gt=0.0, le=300.0)
    simulate_degraded: bool = False


class McpOAuthBrokerUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    scopes: list[str] = Field(min_length=1, max_length=32)
    oauth_access_token: str = Field(min_length=12, max_length=512)
    connect_duration_seconds: float = Field(default=12.0, gt=0.0, le=300.0)
    simulate_degraded: bool = False
