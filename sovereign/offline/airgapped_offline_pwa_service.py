"""R08-F75: Sovereign Air-Gapped Offline PWA & Local Cache domain service."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from sovereign.offline.airgapped_offline_pwa_schema import OfflinePwaRequest

FEATURE_ID = 'R08-F75'
EVENT_TYPE = 'com.kestrel.r08.sovereign_air_gapped_offline_pwa_local_cache.v1'

_f75_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f75_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f75_degraded: set[str] = set()


class AirgapExternalCallError(PermissionError):
    """Raised when an air-gapped enclave reports one or more external network calls."""


def check_f75_rate_limit(tenant_id: str) -> bool:
    return _f75_rate_limiter.allow(tenant_id)


def evaluate_offline_pwa(tenant_id: str, req: OfflinePwaRequest) -> dict[str, Any]:
    started = time.perf_counter()
    if req.external_calls_count > 0:
        raise AirgapExternalCallError(
            f'Air-gap violation for enclave {req.enclave_id}: external_calls_count={req.external_calls_count} must be 0'
        )

    degraded = bool(req.simulate_degraded) or (tenant_id in _f75_degraded) or _f75_circuit.is_open(tenant_id)
    airgap_verified = req.external_calls_count == 0
    airgap_manifest_sha256 = hashlib.sha256(
        json.dumps(
            {
                'tenant_id': tenant_id,
                'enclave_id': req.enclave_id,
                'local_runtime': req.local_runtime,
                'external_calls_count': req.external_calls_count,
                'offline_search_ready': req.offline_search_ready,
                'crdt_reconnect_merge': req.crdt_reconnect_merge,
            },
            sort_keys=True,
            separators=(',', ':'),
        ).encode('utf-8')
    ).hexdigest()

    if degraded:
        _f75_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'enclave_id': req.enclave_id,
                'local_runtime': req.local_runtime,
                'external_calls_count': req.external_calls_count,
                'airgap_verified': airgap_verified,
                'offline_search_ready': req.offline_search_ready,
                'crdt_reconnect_merge': req.crdt_reconnect_merge,
                'airgap_manifest_sha256': airgap_manifest_sha256,
                'mode': 'degraded_indexeddb_readonly',
            },
        }

    _f75_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'enclave_id': req.enclave_id,
            'local_runtime': req.local_runtime,
            'external_calls_count': req.external_calls_count,
            'airgap_verified': airgap_verified,
            'offline_search_ready': req.offline_search_ready,
            'crdt_reconnect_merge': req.crdt_reconnect_merge,
            'airgap_manifest_sha256': airgap_manifest_sha256,
            'mode': 'sovereign_airgap_enclave_verified',
        },
    }
