"""R08-F24: R01 Deterministic PDF & Branded Report Export strict Pydantic v2 schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ReportSection(BaseModel):
    model_config = ConfigDict(extra='forbid')

    heading: str = Field(..., min_length=1, max_length=160)
    body: str = Field(..., min_length=1, max_length=8192)


class PdfExportRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    document_title: str = Field(..., min_length=2, max_length=160)
    brand_name: str = Field(default='Blengpni', min_length=1, max_length=64)
    pdf_profile: Literal['PDF/A-2b', 'PDF/A-1b'] = 'PDF/A-2b'
    sections: list[ReportSection] = Field(..., min_length=1, max_length=50)
    simulate_degraded: bool = False


class PdfExportUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(..., ge=1)
    brand_name: str = Field(default='Blengpni', min_length=1, max_length=64)
    sections: list[ReportSection] = Field(..., min_length=1, max_length=50)
    simulate_degraded: bool = False
