"""R08-F48: Inline patch-edit and commenting on artifacts with unified diff and token savings."""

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

from ux.patch_edit.inline_patch_edit_artifacts_schema import ArtifactPatchEditRequest

FEATURE_ID = 'R08-F48'
EVENT_TYPE = 'com.kestrel.r08.inline_patch_edit_commenting_on_artifacts.v1'

_f48_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f48_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f48_degraded: set[str] = set()


class InvalidPatchRangeError(ValueError):
    """Raised when the requested patch line range is invalid for the source artifact."""


def check_f48_rate_limit(tenant_id: str) -> bool:
    return _f48_rate_limiter.allow(tenant_id)


def evaluate_artifact_patch(tenant_id: str, req: ArtifactPatchEditRequest) -> dict[str, Any]:
    started = time.perf_counter()
    source_lines = req.source_text.splitlines()
    if req.start_line > req.end_line or req.end_line > len(source_lines):
        raise InvalidPatchRangeError(
            f'Invalid patch line range [{req.start_line}, {req.end_line}] for artifact with {len(source_lines)} lines'
        )

    degraded = bool(req.simulate_degraded) or (tenant_id in _f48_degraded) or _f48_circuit.is_open(tenant_id)
    patched_lines = list(source_lines)
    patched_lines[req.start_line - 1 : req.end_line] = req.replacement_text.splitlines()
    patched_text = '\n'.join(patched_lines)

    diff_lines = list(
        difflib.unified_diff(
            source_lines,
            patched_lines,
            fromfile=f'{req.artifact_id}.orig',
            tofile=f'{req.artifact_id}.patched',
            lineterm='',
        )
    )
    token_savings_pct = round(max(0.0, (1.0 - (len(req.replacement_text) / max(1, len(req.source_text)))) * 100.0), 2)
    patched_sha256 = hashlib.sha256(
        json.dumps(
            {
                'tenant_id': tenant_id,
                'artifact_id': req.artifact_id,
                'patched_text': patched_text,
                'diff_lines_count': len(diff_lines),
                'comment': req.comment,
            },
            sort_keys=True,
            separators=(',', ':'),
        ).encode('utf-8')
    ).hexdigest()

    result_payload: dict[str, Any] = {
        'artifact_id': req.artifact_id,
        'patched_text': patched_text,
        'diff_lines_count': len(diff_lines),
        'token_savings_pct': token_savings_pct,
        'patched_sha256': patched_sha256,
        'comment': req.comment,
    }

    if degraded:
        _f48_circuit.record_failure(tenant_id)
        result_payload['mode'] = 'degraded_fuzzy_ast_fallback'
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': result_payload,
        }

    _f48_circuit.record_success(tenant_id)
    result_payload['mode'] = 'inline_patch_edit_active'
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': result_payload,
    }
