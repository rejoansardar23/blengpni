"""R08-F65: Live Screen-Share & Camera Multimodal Co-Pilot domain service."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from multimodal.vision.live_screen_vision_copilot_schema import VisionCopilotRequest

FEATURE_ID = 'R08-F65'
EVENT_TYPE = 'com.kestrel.r08.live_screen_share_camera_multimodal_co_pilot.v1'

_f65_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f65_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f65_degraded: set[str] = set()


class RecordingConsentRequiredError(PermissionError):
    """Raised when a vision co-pilot session lacks recording border opt-in consent."""


def check_f65_rate_limit(tenant_id: str) -> bool:
    return _f65_rate_limiter.allow(tenant_id)


def evaluate_vision_copilot(tenant_id: str, req: VisionCopilotRequest) -> dict[str, Any]:
    started = time.perf_counter()
    if not req.recording_border_opt_in:
        raise RecordingConsentRequiredError('Vision co-pilot sessions require explicit recording_border_opt_in=True')

    degraded = bool(req.simulate_degraded) or (tenant_id in _f65_degraded) or _f65_circuit.is_open(tenant_id)
    sla_under_1200ms = req.frame_to_answer_ms < 1200.0
    session_sha256 = hashlib.sha256(
        json.dumps(
            {
                'tenant_id': tenant_id,
                'capture_source': req.capture_source,
                'fps': req.fps,
                'diff_frames_enabled': req.diff_frames_enabled,
                'recording_border_opt_in': req.recording_border_opt_in,
                'frame_to_answer_ms': req.frame_to_answer_ms,
            },
            sort_keys=True,
            separators=(',', ':'),
        ).encode('utf-8')
    ).hexdigest()

    if degraded:
        _f65_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'capture_source': req.capture_source,
                'fps': req.fps,
                'diff_frames_enabled': req.diff_frames_enabled,
                'recording_border_opt_in': req.recording_border_opt_in,
                'frame_to_answer_ms': req.frame_to_answer_ms,
                'sla_under_1200ms': sla_under_1200ms,
                'session_sha256': session_sha256,
                'mode': 'degraded_snapshot_fallback',
            },
        }

    _f65_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'capture_source': req.capture_source,
            'fps': req.fps,
            'diff_frames_enabled': req.diff_frames_enabled,
            'recording_border_opt_in': req.recording_border_opt_in,
            'frame_to_answer_ms': req.frame_to_answer_ms,
            'sla_under_1200ms': sla_under_1200ms,
            'session_sha256': session_sha256,
            'mode': 'live_vision_copilot_active',
        },
    }
