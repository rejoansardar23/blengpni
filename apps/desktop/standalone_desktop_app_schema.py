"""R08-F39: Pydantic v2 strict schemas for Standalone Desktop Application."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class DesktopSyncRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    device_id: str = Field(min_length=2, max_length=128)
    os_keychain: Literal['macos_keychain', 'windows_credential_manager', 'linux_libsecret'] = 'macos_keychain'
    last_seq: int = Field(ge=0)
    pending_ops: list[str] = Field(min_length=1, max_length=200)
    air_gapped_mode: bool = True
    simulate_degraded: bool = False


class DesktopSyncUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    last_seq: int = Field(ge=0)
    pending_ops: list[str] = Field(min_length=1, max_length=200)
    air_gapped_mode: bool = True
    simulate_degraded: bool = False
