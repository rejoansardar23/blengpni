"""R08-F26: Pydantic v2 strict schemas for R25 Branded Email Edge & Inbound Reply Pipe."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class EmailEdgeDispatchRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    sender_domain: str = Field(min_length=3, max_length=128)
    recipient_email: str = Field(min_length=5, max_length=256)
    subject: str = Field(min_length=1, max_length=256)
    body_text: str = Field(min_length=1, max_length=16384)
    mta_sts_mode: Literal['enforce', 'testing'] = 'enforce'
    tls_required: bool = True
    thread_id: str = Field(min_length=2, max_length=128)
    simulate_degraded: bool = False


class EmailEdgeDispatchUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    subject: str = Field(min_length=1, max_length=256)
    body_text: str = Field(min_length=1, max_length=16384)
    mta_sts_mode: Literal['enforce', 'testing'] = 'enforce'
    tls_required: bool = True
    simulate_degraded: bool = False
