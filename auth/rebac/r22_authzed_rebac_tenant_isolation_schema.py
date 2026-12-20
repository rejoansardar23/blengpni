"""R08-F09: R22 Authzed ReBAC & Tenant Isolation strict Pydantic v2 schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class RebacTuple(BaseModel):
    model_config = ConfigDict(extra='forbid')

    object_type: str = Field(..., min_length=1, max_length=64)
    object_id: str = Field(..., min_length=1, max_length=128)
    relation: Literal['owner', 'editor', 'viewer', 'member']
    subject_id: str = Field(..., min_length=1, max_length=128)
    subject_tenant_id: str = Field(..., min_length=1, max_length=128)


class RebacCheckRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    subject_id: str = Field(..., min_length=1, max_length=128)
    permission: Literal['read', 'write', 'delete', 'admin']
    resource_type: str = Field(..., min_length=1, max_length=64)
    resource_id: str = Field(..., min_length=1, max_length=128)
    tuples: list[RebacTuple] = Field(..., min_length=1, max_length=128)
    zed_token: str | None = None
    simulate_degraded: bool = False


class RebacCheckUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(..., ge=1)
    permission: Literal['read', 'write', 'delete', 'admin']
    tuples: list[RebacTuple] = Field(..., min_length=1, max_length=128)
    zed_token: str | None = None
    simulate_degraded: bool = False
