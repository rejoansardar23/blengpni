"""R08-F35: Pydantic v2 strict schemas for Self-Optimizing Autonomous Domain Agent v2."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class AgentPlanNode(BaseModel):
    model_config = ConfigDict(extra='forbid')

    node_id: str = Field(min_length=1, max_length=64)
    action: str = Field(min_length=2, max_length=128)
    depends_on: list[str] = Field(default_factory=list, max_length=32)


class AutonomousAgentRunRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    agent_name: str = Field(min_length=2, max_length=128)
    max_steps: int = Field(default=10, ge=1, le=50)
    nodes: list[AgentPlanNode] = Field(min_length=1, max_length=50)
    simulate_degraded: bool = False


class AutonomousAgentRunUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    max_steps: int = Field(default=10, ge=1, le=50)
    nodes: list[AgentPlanNode] = Field(min_length=1, max_length=50)
    simulate_degraded: bool = False
