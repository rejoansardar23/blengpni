"""R08-F27: Pydantic v2 strict schemas for SSO (SAML/OIDC), SCIM & Immutable Audit Log."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class EnterpriseScimSyncRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    idp_provider: Literal['okta_oidc', 'azure_saml', 'google_workspace_oidc'] = 'okta_oidc'
    scim_group: str = Field(min_length=2, max_length=128)
    target_tenant_id: str = Field(min_length=1, max_length=128)
    add_members: list[str] = Field(default_factory=list, max_length=256)
    remove_members: list[str] = Field(default_factory=list, max_length=256)
    prev_audit_hash: str = Field(min_length=64, max_length=64, pattern=r'^[0-9a-fA-F]{64}$')
    simulate_degraded: bool = False


class EnterpriseScimSyncUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    add_members: list[str] = Field(default_factory=list, max_length=256)
    remove_members: list[str] = Field(default_factory=list, max_length=256)
    prev_audit_hash: str = Field(min_length=64, max_length=64, pattern=r'^[0-9a-fA-F]{64}$')
    simulate_degraded: bool = False
