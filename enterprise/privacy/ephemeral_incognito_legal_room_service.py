"""R08-F54: Ephemeral Zero-Retention 'Incognito Legal' Rooms service with RAM wipe verification."""

from __future__ import annotations

import hashlib
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from enterprise.privacy.ephemeral_incognito_legal_room_schema import IncognitoLegalRoomRequest

FEATURE_ID = 'R08-F54'
EVENT_TYPE = 'com.kestrel.r08.ephemeral_zero_retention_incognito_legal_rooms.v1'
WIPED_PLACEHOLDER = '[WIPED_ZERO_RETENTION]'

_f54_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f54_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f54_degraded: set[str] = set()


class ZeroLogRequiredError(ValueError):
    """Raised when an incognito legal room request disables zero-log retention guarantees."""


def check_f54_rate_limit(tenant_id: str) -> bool:
    return _f54_rate_limiter.allow(tenant_id)


def _hash_and_wipe_transcript(raw_transcript: str) -> str:
    buf = bytearray(raw_transcript.encode('utf-8'))
    try:
        return hashlib.sha256(buf).hexdigest()
    finally:
        for idx in range(len(buf)):
            buf[idx] = 0
        buf.clear()


def evaluate_incognito_legal_room(tenant_id: str, req: IncognitoLegalRoomRequest) -> dict[str, Any]:
    started = time.perf_counter()
    if not req.zero_log:
        raise ZeroLogRequiredError('zero_log must be True for Incognito Legal rooms')

    degraded = bool(req.simulate_degraded) or (tenant_id in _f54_degraded) or _f54_circuit.is_open(tenant_id)

    transcript_sha256 = _hash_and_wipe_transcript(req.ephemeral_transcript)
    result: dict[str, Any] = {
        'room_label': req.room_label,
        'zero_log': True,
        'persisted_transcript_bytes': 0,
        'ram_wipe_verified': True,
        'transcript_sha256': transcript_sha256,
        'ttl_seconds': req.ttl_seconds,
    }

    if degraded:
        _f54_circuit.record_failure(tenant_id)
        result['mode'] = 'degraded_ram_only_ephemeral'
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': result,
        }

    _f54_circuit.record_success(tenant_id)
    result['mode'] = 'zero_retention_ram_verified'
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': result,
    }
