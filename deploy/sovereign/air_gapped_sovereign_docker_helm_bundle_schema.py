"""R08-F31: Pydantic v2 strict schemas for Air-Gapped Sovereign Docker/Helm Bundle."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class SovereignBundleRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    release_version: str = Field(min_length=2, max_length=64)
    helm_chart: str = Field(min_length=2, max_length=128)
    oci_images: list[str] = Field(min_length=1, max_length=64)
    air_gapped_strict: bool = True
    estimated_boot_seconds: float = Field(default=45.0, gt=0.0, le=600.0)
    simulate_degraded: bool = False


class SovereignBundleUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    oci_images: list[str] = Field(min_length=1, max_length=64)
    air_gapped_strict: bool = True
    estimated_boot_seconds: float = Field(default=45.0, gt=0.0, le=600.0)
    simulate_degraded: bool = False
