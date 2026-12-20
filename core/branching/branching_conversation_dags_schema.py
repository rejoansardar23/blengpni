"""R08-F07: Branching Conversation DAGs strict Pydantic v2 schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ConversationBranchNode(BaseModel):
    model_config = ConfigDict(extra='forbid')

    node_id: str = Field(..., min_length=1, max_length=128)
    role: Literal['system', 'user', 'assistant', 'tool'] = 'user'
    content_summary: str = Field(..., min_length=1, max_length=1024)


class ConversationBranchEdge(BaseModel):
    model_config = ConfigDict(extra='forbid')

    parent_id: str = Field(..., min_length=1, max_length=128)
    child_id: str = Field(..., min_length=1, max_length=128)


class BranchingDagRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    conversation_id: str = Field(..., min_length=1, max_length=128)
    nodes: list[ConversationBranchNode] = Field(..., min_length=1, max_length=128)
    edges: list[ConversationBranchEdge] = Field(default_factory=list, max_length=256)
    retry_attempt: int = Field(default=0, ge=0, le=5)
    simulate_degraded: bool = False


class BranchingDagUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(..., ge=1)
    nodes: list[ConversationBranchNode] = Field(..., min_length=1, max_length=128)
    edges: list[ConversationBranchEdge] = Field(default_factory=list, max_length=256)
    retry_attempt: int = Field(default=0, ge=0, le=5)
    simulate_degraded: bool = False
