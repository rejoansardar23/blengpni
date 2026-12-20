"""R08-F30: Pydantic v2 strict schemas for R34 Neural OCR & R43 Attachment Ingestion."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class OcrWordBox(BaseModel):
    model_config = ConfigDict(extra='forbid')

    text: str = Field(min_length=1, max_length=256)
    confidence: float = Field(ge=0.0, le=1.0)
    x: float = Field(ge=0.0, le=1.0)
    y: float = Field(ge=0.0, le=1.0)
    w: float = Field(gt=0.0, le=1.0)
    h: float = Field(gt=0.0, le=1.0)


class OcrExtractionRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    attachment_name: str = Field(min_length=2, max_length=160)
    page_count: int = Field(default=1, ge=1, le=500)
    words: list[OcrWordBox] = Field(min_length=1, max_length=500)
    table_rows: list[list[str]] = Field(default_factory=list, max_length=100)
    simulate_degraded: bool = False


class OcrExtractionUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(ge=1)
    page_count: int = Field(default=1, ge=1, le=500)
    words: list[OcrWordBox] = Field(min_length=1, max_length=500)
    table_rows: list[list[str]] = Field(default_factory=list, max_length=100)
    simulate_degraded: bool = False
