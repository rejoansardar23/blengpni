"""R08-F33: Pydantic v2 strict schemas for Full i18n, RTL & Regional Compliance Pack."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class I18nBundleRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    locale: str = Field(default='en-US', pattern=r'^[a-z]{2}(-[A-Z]{2})?$')
    region_policy: Literal['gdpr_eu', 'dpdp_in', 'ccpa_us', 'global'] = 'global'
    messages: dict[str, str] = Field(min_length=1, max_length=500)
    simulate_degraded: bool = False


class I18nBundleUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    region_policy: Literal['gdpr_eu', 'dpdp_in', 'ccpa_us', 'global'] = 'global'
    messages: dict[str, str] = Field(min_length=1, max_length=500)
    simulate_degraded: bool = False
