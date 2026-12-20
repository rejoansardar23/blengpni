"""R08-F69: Pydantic v2 strict schemas for Branching Tree-Chat & Forkable Team Threads."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class TreeChatNode(BaseModel):
    model_config = ConfigDict(extra='forbid')

    node_id: str = Field(min_length=1, max_length=64)
    parent_id: str | None = None
    role: Literal['user', 'assistant', 'system'] = 'user'
    kv_prefix_cached: bool = True


class TreeChatRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    thread_slug: str = Field(min_length=2, max_length=128)
    nodes: list[TreeChatNode] = Field(min_length=1, max_length=200)
    branch_switch_ms: float = Field(default=18.5, ge=0.1, le=5000.0)
    inherited_acl: bool = True
    simulate_degraded: bool = False


class TreeChatUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    nodes: list[TreeChatNode] = Field(min_length=1, max_length=200)
    branch_switch_ms: float = Field(default=15.0, ge=0.1, le=5000.0)
    inherited_acl: bool = True
    simulate_degraded: bool = False
