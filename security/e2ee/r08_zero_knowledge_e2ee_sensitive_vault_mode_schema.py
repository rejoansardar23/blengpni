"""R08-F18: Pydantic v2 strict schemas for R08 Zero-Knowledge E2EE Sensitive Vault Mode."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class VaultRebacTuple(BaseModel):
    model_config = ConfigDict(extra='forbid')

    subject_id: str = Field(min_length=1, max_length=128)
    relation: Literal['vault_owner', 'vault_writer', 'vault_reader']
    vault_id: str = Field(min_length=2, max_length=128)
    tenant_id: str = Field(min_length=1, max_length=128)


class ZkVaultSealRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    vault_id: str = Field(min_length=2, max_length=128)
    purpose: str = Field(default='sensitive_record', min_length=2, max_length=64)
    secret_plaintext: str = Field(min_length=1, max_length=16384)
    rebac_tuples: list[VaultRebacTuple] = Field(default_factory=list, max_length=64)
    simulate_degraded: bool = False


class ZkVaultUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    secret_plaintext: str = Field(min_length=1, max_length=16384)
    rebac_tuples: list[VaultRebacTuple] = Field(default_factory=list, max_length=64)
    simulate_degraded: bool = False
