"""R08-F53: Pydantic v2 strict schemas for Immutable WORM Compliance Archive & eDiscovery UI."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class WormArchiveRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    case_id: str = Field(min_length=2, max_length=128)
    custodian_emails: list[str] = Field(min_length=1, max_length=50)
    legal_hold_active: bool = True
    retention_days: int = Field(default=2555, ge=1, le=36500)
    export_latency_ms: float = Field(default=420.0, gt=0.0, le=30000.0)
    simulate_degraded: bool = False


class WormArchiveUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    legal_hold_active: bool = True
    retention_days: int = Field(default=2555, ge=1, le=36500)
    export_latency_ms: float = Field(default=380.0, gt=0.0, le=30000.0)
    simulate_degraded: bool = False
