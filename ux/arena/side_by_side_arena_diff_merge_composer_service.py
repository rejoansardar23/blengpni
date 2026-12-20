"""R08-F42: Multi-model arena diff-merge composer with per-turn token cap enforcement."""

from __future__ import annotations

import difflib
import hashlib
import json
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from ux.arena.side_by_side_arena_diff_merge_composer_schema import ArenaDiffMergeRequest

FEATURE_ID = 'R08-F42'
EVENT_TYPE = 'com.kestrel.r08.side_by_side_arena_diff_merge_composer.v1'

_f42_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f42_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f42_degraded: set[str] = set()


class TokenCapExceededError(ValueError):
    """Raised when combined multi-model candidate tokens exceed max_turn_tokens."""


def check_f42_rate_limit(tenant_id: str) -> bool:
    return _f42_rate_limiter.allow(tenant_id)


def evaluate_arena_diff_merge(tenant_id: str, req: ArenaDiffMergeRequest) -> dict[str, Any]:
    started = time.perf_counter()
    total_tokens = sum(c.tokens_used for c in req.candidates)
    if total_tokens > req.max_turn_tokens:
        raise TokenCapExceededError(f'Combined arena tokens {total_tokens} exceed per-turn cap {req.max_turn_tokens}')

    degraded = bool(req.simulate_degraded) or (tenant_id in _f42_degraded) or _f42_circuit.is_open(tenant_id)
    base_lines = req.candidates[0].output_text.splitlines()
    cmp_lines = req.candidates[1].output_text.splitlines()
    diff_lines = list(
        difflib.unified_diff(
            base_lines,
            cmp_lines,
            fromfile=req.candidates[0].model_id,
            tofile=req.candidates[1].model_id,
            lineterm='',
        )
    )
    winner_text = next(
        (c.output_text for c in req.candidates if c.model_id == req.winner_model_id),
        req.candidates[0].output_text,
    )
    merged_output_sha256 = hashlib.sha256(
        json.dumps(
            {
                'tenant_id': tenant_id,
                'prompt_title': req.prompt_title,
                'winner_model_id': req.winner_model_id,
                'winner_text': winner_text,
                'diff_lines_count': len(diff_lines),
            },
            sort_keys=True,
            separators=(',', ':'),
        ).encode('utf-8')
    ).hexdigest()

    if degraded:
        _f42_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'prompt_title': req.prompt_title,
                'winner_model_id': req.winner_model_id,
                'candidate_count': len(req.candidates),
                'total_tokens': total_tokens,
                'diff_lines_count': len(diff_lines),
                'merged_output_sha256': merged_output_sha256,
                'mode': 'degraded_single_winner_pane',
            },
        }

    _f42_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'prompt_title': req.prompt_title,
            'winner_model_id': req.winner_model_id,
            'candidate_count': len(req.candidates),
            'total_tokens': total_tokens,
            'diff_lines_count': len(diff_lines),
            'merged_output_sha256': merged_output_sha256,
            'mode': 'multi_pane_diff_merge_active',
        },
    }
