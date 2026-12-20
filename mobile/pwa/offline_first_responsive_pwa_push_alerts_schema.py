"""R08-F34: Pydantic v2 strict schemas for Offline-First Responsive PWA & Push Alerts."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class OfflineMutation(BaseModel):
    model_config = ConfigDict(extra='forbid')

    mutation_id: str = Field(min_length=2, max_length=64)
    entity_id: str = Field(min_length=1, max_length=128)
    client_ts_ms: int = Field(ge=0)
    server_ts_ms: int = Field(ge=0)
    op_type: Literal['upsert', 'delete'] = 'upsert'


class PwaSyncRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    device_id: str = Field(min_length=2, max_length=128)
    last_sync_cursor: int = Field(ge=0)
    lighthouse_pwa_score: int = Field(default=98, ge=0, le=100)
    mutations: list[OfflineMutation] = Field(min_length=1, max_length=200)
    push_subscription_active: bool = True
    simulate_degraded: bool = False


class PwaSyncUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    last_sync_cursor: int = Field(ge=0)
    lighthouse_pwa_score: int = Field(default=98, ge=0, le=100)
    mutations: list[OfflineMutation] = Field(min_length=1, max_length=200)
    push_subscription_active: bool = True
    simulate_degraded: bool = False
