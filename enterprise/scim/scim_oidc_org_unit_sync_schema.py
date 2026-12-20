"""R08-F51: Pydantic v2 strict schemas for SCIM 2.0, OIDC Group-Sync & Org-Unit Workspaces."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ScimOrgUnitRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    idp_provider: Literal['okta', 'entra_id', 'google_workspace'] = 'okta'
    org_unit_name: str = Field(min_length=2, max_length=128)
    org_unit_tenant_claim: str = Field(min_length=2, max_length=128)
    group_count: int = Field(default=10, ge=1, le=5000)
    sync_duration_sec: float = Field(default=42.5, gt=0.0, le=3600.0)
    simulate_degraded: bool = False


class ScimOrgUnitUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    org_unit_tenant_claim: str = Field(min_length=2, max_length=128)
    group_count: int = Field(default=12, ge=1, le=5000)
    sync_duration_sec: float = Field(default=31.0, gt=0.0, le=3600.0)
    simulate_degraded: bool = False
