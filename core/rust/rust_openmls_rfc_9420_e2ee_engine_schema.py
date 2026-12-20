"""R08-F01: Rust OpenMLS RFC-9420 E2EE Engine strict Pydantic v2 schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class MlsTransitionEdge(BaseModel):
    model_config = ConfigDict(extra='forbid')

    source_state: str = Field(..., min_length=1, max_length=64)
    target_state: str = Field(..., min_length=1, max_length=64)


class OpenMlsEpochRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    group_id: str = Field(..., min_length=3, max_length=128)
    cipher_suite: Literal[
        'MLS_128_DHKEMX25519_AES128GCM_SHA256_Ed25519',
        'MLS_256_DHKEMP384_AES256GCM_SHA384_P384',
    ] = 'MLS_128_DHKEMX25519_AES128GCM_SHA256_Ed25519'
    epoch: int = Field(default=1, ge=0, le=1_000_000)
    member_leaf_ids: list[str] = Field(..., min_length=1, max_length=256)
    state_nodes: list[str] = Field(
        default_factory=lambda: ['init', 'commit', 'ratchet', 'checkpoint'],
        min_length=1,
        max_length=64,
    )
    state_edges: list[MlsTransitionEdge] = Field(
        default_factory=lambda: [
            MlsTransitionEdge(source_state='init', target_state='commit'),
            MlsTransitionEdge(source_state='commit', target_state='ratchet'),
            MlsTransitionEdge(source_state='ratchet', target_state='checkpoint'),
        ],
        max_length=128,
    )
    plaintext_welcome: str = Field(default='mls-epoch-handshake', min_length=1, max_length=4096)
    simulate_degraded: bool = False


class OpenMlsEpochUpdateRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    expected_version: int = Field(..., ge=1)
    epoch: int = Field(..., ge=0, le=1_000_000)
    member_leaf_ids: list[str] = Field(..., min_length=1, max_length=256)
    state_nodes: list[str] = Field(
        default_factory=lambda: ['init', 'commit', 'ratchet', 'checkpoint'],
        min_length=1,
        max_length=64,
    )
    state_edges: list[MlsTransitionEdge] = Field(
        default_factory=lambda: [
            MlsTransitionEdge(source_state='init', target_state='commit'),
            MlsTransitionEdge(source_state='commit', target_state='ratchet'),
            MlsTransitionEdge(source_state='ratchet', target_state='checkpoint'),
        ],
        max_length=128,
    )
    plaintext_welcome: str = Field(default='mls-epoch-rekey', min_length=1, max_length=4096)
    simulate_degraded: bool = False
