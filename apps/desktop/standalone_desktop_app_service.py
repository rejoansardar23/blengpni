"""R08-F39: Standalone Desktop Application AES-256-GCM encrypted delta sync service."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import time
from typing import Any

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)
from open_webui.utils.blengpni_auth_guard import get_validated_signing_secret

from apps.desktop.standalone_desktop_app_schema import DesktopSyncRequest

FEATURE_ID = 'R08-F39'
EVENT_TYPE = 'com.kestrel.r08.standalone_desktop_application.v1'

_f39_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f39_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f39_degraded: set[str] = set()


def check_f39_rate_limit(tenant_id: str) -> bool:
    return _f39_rate_limiter.allow(tenant_id)


def evaluate_desktop_sync(tenant_id: str, req: DesktopSyncRequest) -> dict[str, Any]:
    started = time.perf_counter()
    degraded = bool(req.simulate_degraded) or (tenant_id in _f39_degraded) or _f39_circuit.is_open(tenant_id)

    ops_summary = {
        'tenant_id': tenant_id,
        'device_id': req.device_id,
        'os_keychain': req.os_keychain,
        'last_seq': req.last_seq,
        'pending_ops': list(req.pending_ops),
        'air_gapped_mode': req.air_gapped_mode,
    }
    plaintext_bytes = json.dumps(ops_summary, sort_keys=True, separators=(',', ':')).encode('utf-8')
    delta_sha256 = hashlib.sha256(plaintext_bytes).hexdigest()
    next_seq = req.last_seq + len(req.pending_ops)

    key = hashlib.sha256(get_validated_signing_secret() + b':' + tenant_id.encode('utf-8')).digest()
    nonce = os.urandom(12)
    ct = AESGCM(key).encrypt(nonce, plaintext_bytes, tenant_id.encode('utf-8'))
    encrypted_delta_b64 = base64.b64encode(nonce + ct).decode('ascii')

    result_payload: dict[str, Any] = {
        'device_id': req.device_id,
        'os_keychain': req.os_keychain,
        'last_seq': req.last_seq,
        'next_seq': next_seq,
        'ops_count': len(req.pending_ops),
        'delta_sha256': delta_sha256,
        'encrypted_delta_b64': encrypted_delta_b64,
        'cipher': 'AES-256-GCM',
        'air_gapped_mode': req.air_gapped_mode,
        'air_gapped_ready': True,
    }

    if degraded:
        _f39_circuit.record_failure(tenant_id)
        result_payload['mode'] = 'degraded_local_sqlite_only'
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': result_payload,
        }

    _f39_circuit.record_success(tenant_id)
    result_payload['mode'] = 'desktop_sync_encrypted_delta_active'
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': result_payload,
    }
