"""R08-F13: R03 CloudEvents & Durable Workflow Bridge strict Pydantic v2 schemas."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class WorkflowOutboxRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    workflow_id: str = Field(..., min_length=2, max_length=128)
    event_type: str = Field(default='com.kestrel.workflow.triggered.v1', min_length=3, max_length=128)
    payload_data: dict[str, str | int | float | bool] = Field(default_factory=dict)
    delivery_attempt: int = Field(default=1, ge=1, le=10)
    simulate_degraded: bool = False


class WorkflowOutboxUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(..., ge=1)
    event_type: str = Field(..., min_length=3, max_length=128)
    payload_data: dict[str, str | int | float | bool] = Field(default_factory=dict)
    delivery_attempt: int = Field(default=1, ge=1, le=10)
    simulate_degraded: bool = False
