"""R08-F71: Pydantic v2 strict schemas for R03 Workflow Trigger Cards & Live Run Monitor."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class WorkflowTriggerRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    workflow_slug: str = Field(min_length=2, max_length=128)
    trigger_feedback_ms: float = Field(default=185.0, ge=1.0, le=30000.0)
    r22_exec_scope_verified: bool = True
    simulate_degraded: bool = False


class WorkflowTriggerUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    trigger_feedback_ms: float = Field(default=140.0, ge=1.0, le=30000.0)
    r22_exec_scope_verified: bool = True
    simulate_degraded: bool = False
