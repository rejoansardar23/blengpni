"""R08-F05: Local Ollama VRAM Profiler strict Pydantic v2 schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PolicyDagEdge(BaseModel):
    model_config = ConfigDict(extra='forbid')

    source_node: str = Field(..., min_length=1, max_length=64)
    target_node: str = Field(..., min_length=1, max_length=64)


class VramProfilerRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    model_name: str = Field(..., min_length=2, max_length=128)
    quantization: Literal['q4_k_m', 'q5_k_m', 'q8_0', 'fp16'] = 'q4_k_m'
    context_length: int = Field(default=8192, ge=512, le=131072)
    available_vram_gb: float = Field(..., gt=0.5, le=1024.0)
    policy_nodes: list[str] = Field(
        default_factory=lambda: ['ingest', 'quant_check', 'kv_budget', 'admit'],
        min_length=1,
        max_length=64,
    )
    policy_edges: list[PolicyDagEdge] = Field(
        default_factory=lambda: [
            PolicyDagEdge(source_node='ingest', target_node='quant_check'),
            PolicyDagEdge(source_node='quant_check', target_node='kv_budget'),
            PolicyDagEdge(source_node='kv_budget', target_node='admit'),
        ],
        max_length=128,
    )
    simulate_degraded: bool = False


class VramProfilerUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(..., ge=1)
    quantization: Literal['q4_k_m', 'q5_k_m', 'q8_0', 'fp16'] = 'q4_k_m'
    context_length: int = Field(default=8192, ge=512, le=131072)
    available_vram_gb: float = Field(..., gt=0.5, le=1024.0)
    policy_nodes: list[str] = Field(
        default_factory=lambda: ['ingest', 'quant_check', 'kv_budget', 'admit'],
        min_length=1,
        max_length=64,
    )
    policy_edges: list[PolicyDagEdge] = Field(
        default_factory=lambda: [
            PolicyDagEdge(source_node='ingest', target_node='quant_check'),
            PolicyDagEdge(source_node='quant_check', target_node='kv_budget'),
            PolicyDagEdge(source_node='kv_budget', target_node='admit'),
        ],
        max_length=128,
    )
    simulate_degraded: bool = False
