"""R08-F58: Memory Conflict Detector & Provenance Citations domain service."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from memory.conflicts.memory_conflict_detector_schema import MemoryConflictRequest

FEATURE_ID = 'R08-F58'
EVENT_TYPE = 'com.kestrel.r08.memory_conflict_detector_provenance_citations.v1'

_f58_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f58_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f58_degraded: set[str] = set()


class ProvenanceRequiredError(ValueError):
    """Raised when a memory conflict evaluation is missing a provenance source_thread_id."""


def check_f58_rate_limit(tenant_id: str) -> bool:
    return _f58_rate_limiter.allow(tenant_id)


def evaluate_memory_conflict(tenant_id: str, req: MemoryConflictRequest) -> dict[str, Any]:
    started = time.perf_counter()
    source_thread_id = req.source_thread_id.strip()
    if not source_thread_id:
        raise ProvenanceRequiredError('source_thread_id is required for memory conflict provenance citations')

    degraded = bool(req.simulate_degraded) or (tenant_id in _f58_degraded) or _f58_circuit.is_open(tenant_id)
    conflict_detected = req.contradiction_score >= req.threshold
    resolution_action = 'prompt_user_resolve_card' if conflict_detected else 'auto_merge_verified'
    provenance_sha256 = hashlib.sha256(
        json.dumps(
            {
                'tenant_id': tenant_id,
                'source_thread_id': source_thread_id,
                'claim_a': req.claim_a,
                'claim_b': req.claim_b,
                'contradiction_score': req.contradiction_score,
                'threshold': req.threshold,
            },
            sort_keys=True,
            separators=(',', ':'),
        ).encode('utf-8')
    ).hexdigest()

    if degraded:
        _f58_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'conflict_detected': conflict_detected,
                'contradiction_score': req.contradiction_score,
                'threshold': req.threshold,
                'source_thread_id': source_thread_id,
                'resolution_action': resolution_action,
                'provenance_sha256': provenance_sha256,
                'mode': 'degraded_lexical_fallback',
            },
        }

    _f58_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'conflict_detected': conflict_detected,
            'contradiction_score': req.contradiction_score,
            'threshold': req.threshold,
            'source_thread_id': source_thread_id,
            'resolution_action': resolution_action,
            'provenance_sha256': provenance_sha256,
            'mode': 'live_conflict_detector',
        },
    }
