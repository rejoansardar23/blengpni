"""R08-F56: Pydantic v2 strict schemas for Transparent Personal & Team Memory Ledger UI."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class MemoryLedgerRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    scope: Literal['personal', 'team'] = 'personal'
    memory_key: str = Field(min_length=2, max_length=128)
    memory_value: str = Field(min_length=1, max_length=4000)
    base_confidence: float = Field(default=0.95, gt=0.0, le=1.0)
    age_days: int = Field(default=0, ge=0, le=3650)
    ttl_days: int = Field(default=180, ge=1, le=3650)
    owner_role_approved: bool = True
    simulate_degraded: bool = False


class MemoryLedgerUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    memory_value: str = Field(min_length=1, max_length=4000)
    base_confidence: float = Field(default=0.95, gt=0.0, le=1.0)
    age_days: int = Field(default=0, ge=0, le=3650)
    ttl_days: int = Field(default=180, ge=1, le=3650)
    owner_role_approved: bool = True
    simulate_degraded: bool = False
