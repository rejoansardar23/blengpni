"""R08-F59: Pydantic v2 strict schemas for Visual Bounding-Box Citation Grounding Viewer."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class BboxCoord(BaseModel):
    model_config = ConfigDict(extra='forbid')

    page: int = Field(ge=1, le=10000)
    x0: float = Field(ge=0.0, le=1.0)
    y0: float = Field(ge=0.0, le=1.0)
    x1: float = Field(ge=0.0, le=1.0)
    y1: float = Field(ge=0.0, le=1.0)


class BboxCitationRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    document_id: str = Field(min_length=2, max_length=128)
    quoted_span: str = Field(min_length=2, max_length=2000)
    bboxes: list[BboxCoord] = Field(min_length=1, max_length=50)
    acl_verified: bool = True
    simulate_degraded: bool = False


class BboxCitationUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    bboxes: list[BboxCoord] = Field(min_length=1, max_length=50)
    acl_verified: bool = True
    simulate_degraded: bool = False
