"""R08-F62: Pydantic v2 strict schemas for One-Click Thread-to-R41 Deep Notebook Handoff."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class NotebookHandoffRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    thread_id: str = Field(min_length=2, max_length=128)
    target_notebook_id: str = Field(min_length=2, max_length=128)
    presigned_manifest_count: int = Field(default=0, ge=0, le=1000)
    acl_preserved: bool = True
    transfer_ms: float = Field(default=620.0, ge=10.0, le=60000.0)
    simulate_degraded: bool = False


class NotebookHandoffUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    target_notebook_id: str = Field(min_length=2, max_length=128)
    presigned_manifest_count: int = Field(default=0, ge=0, le=1000)
    acl_preserved: bool = True
    transfer_ms: float = Field(default=540.0, ge=10.0, le=60000.0)
    simulate_degraded: bool = False
