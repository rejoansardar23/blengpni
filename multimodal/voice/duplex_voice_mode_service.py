"""R08-F63: Low-Latency Duplex Voice Mode (R10 + R02) domain service."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from multimodal.voice.duplex_voice_mode_schema import DuplexVoiceRequest

FEATURE_ID = 'R08-F63'
EVENT_TYPE = 'com.kestrel.r08.low_latency_duplex_voice_mode_r10_r02.v1'

_f63_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f63_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f63_degraded: set[str] = set()


class BargeInAecRequiredError(ValueError):
    """Raised when acoustic echo cancellation (AEC) is disabled for duplex voice barge-in."""


def check_f63_rate_limit(tenant_id: str) -> bool:
    return _f63_rate_limiter.allow(tenant_id)


def evaluate_duplex_voice_session(tenant_id: str, req: DuplexVoiceRequest) -> dict[str, Any]:
    started = time.perf_counter()
    if not req.aec_enabled:
        raise BargeInAecRequiredError('Duplex voice barge-in requires explicit aec_enabled=True')

    degraded = bool(req.simulate_degraded) or (tenant_id in _f63_degraded) or _f63_circuit.is_open(tenant_id)
    sla_under_650ms = req.voice_to_voice_ms < 650.0
    voice_session_sha256 = hashlib.sha256(
        json.dumps(
            {
                'tenant_id': tenant_id,
                'session_label': req.session_label,
                'vad_mode': req.vad_mode,
                'aec_enabled': req.aec_enabled,
                'voice_to_voice_ms': req.voice_to_voice_ms,
                'zero_cloud_asr': req.zero_cloud_asr,
            },
            sort_keys=True,
            separators=(',', ':'),
        ).encode('utf-8')
    ).hexdigest()

    if degraded:
        _f63_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'session_label': req.session_label,
                'vad_mode': req.vad_mode,
                'aec_enabled': req.aec_enabled,
                'voice_to_voice_ms': req.voice_to_voice_ms,
                'sla_under_650ms': sla_under_650ms,
                'zero_cloud_asr': req.zero_cloud_asr,
                'voice_session_sha256': voice_session_sha256,
                'mode': 'degraded_half_duplex_fallback',
            },
        }

    _f63_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'session_label': req.session_label,
            'vad_mode': req.vad_mode,
            'aec_enabled': req.aec_enabled,
            'voice_to_voice_ms': req.voice_to_voice_ms,
            'sla_under_650ms': sla_under_650ms,
            'zero_cloud_asr': req.zero_cloud_asr,
            'voice_session_sha256': voice_session_sha256,
            'mode': 'duplex_voice_r10_r02_active',
        },
    }
