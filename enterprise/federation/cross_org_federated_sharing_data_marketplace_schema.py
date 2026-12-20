"""R08-F37: Pydantic v2 strict schemas for Cross-Org Federated Sharing & Data Marketplace."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class FederationHandshakeRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    peer_org_id: str = Field(min_length=2, max_length=128)
    offered_capabilities: list[str] = Field(min_length=1, max_length=32)
    peer_capabilities: list[str] = Field(min_length=1, max_length=32)
    simulate_degraded: bool = False


class FederationHandshakeUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    offered_capabilities: list[str] = Field(min_length=1, max_length=32)
    peer_capabilities: list[str] = Field(min_length=1, max_length=32)
    simulate_degraded: bool = False
