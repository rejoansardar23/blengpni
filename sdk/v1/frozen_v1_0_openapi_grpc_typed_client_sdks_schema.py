"""R08-F16: Pydantic v2 strict schemas for Frozen v1.0 OpenAPI/gRPC & Typed Client SDKs."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class SdkContractRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    api_version: str = Field(default='v1.0', pattern=r'^v\d+\.\d+$')
    spec_format: Literal['openapi_3_1', 'grpc_proto3'] = 'openapi_3_1'
    frozen_baseline_hash: str = Field(min_length=64, max_length=64, pattern=r'^[0-9a-fA-F]{64}$')
    candidate_spec_hash: str = Field(min_length=64, max_length=64, pattern=r'^[0-9a-fA-F]{64}$')
    target_languages: list[Literal['python', 'typescript', 'go', 'rust']] = Field(min_length=1, max_length=8)
    grant_scopes: list[str] = Field(default_factory=lambda: ['sdk:read'], min_length=1, max_length=16)
    simulate_degraded: bool = False


class SdkContractUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    candidate_spec_hash: str = Field(min_length=64, max_length=64, pattern=r'^[0-9a-fA-F]{64}$')
    target_languages: list[Literal['python', 'typescript', 'go', 'rust']] = Field(min_length=1, max_length=8)
    grant_scopes: list[str] = Field(default_factory=lambda: ['sdk:read'], min_length=1, max_length=16)
    simulate_degraded: bool = False
