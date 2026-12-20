"""R08-F34: Domain logic for Offline-First Responsive PWA & Push Alerts."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from mobile.pwa.offline_first_responsive_pwa_push_alerts_schema import (
    PwaSyncRequest,
)

FEATURE_ID = 'R08-F34'
EVENT_TYPE = 'com.kestrel.r08.offline_first_responsive_pwa_push_alerts.v1'

_f34_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f34_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f34_degraded: set[str] = set()


def check_f34_rate_limit(tenant_id: str) -> bool:
    return _f34_rate_limiter.allow(tenant_id)


def _sha256_hex(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(',', ':')).encode('utf-8')
    return hashlib.sha256(canonical).hexdigest()


def evaluate_pwa_sync(tenant_id: str, req: PwaSyncRequest) -> dict[str, Any]:
    started = time.perf_counter()
    degraded = bool(req.simulate_degraded) or (tenant_id in _f34_degraded) or _f34_circuit.is_open(tenant_id)

    applied_ids = [m.mutation_id for m in req.mutations if m.client_ts_ms >= m.server_ts_ms]
    conflict_ids = [m.mutation_id for m in req.mutations if m.client_ts_ms < m.server_ts_ms]
    next_sync_cursor = req.last_sync_cursor + len(applied_ids)
    sla_lighthouse_pwa_95 = req.lighthouse_pwa_score >= 95

    sync_digest_sha256 = _sha256_hex(
        {
            'tenant_id': tenant_id,
            'device_id': req.device_id,
            'last_sync_cursor': req.last_sync_cursor,
            'next_sync_cursor': next_sync_cursor,
            'applied_ids': applied_ids,
            'conflict_ids': conflict_ids,
            'lighthouse_pwa_score': req.lighthouse_pwa_score,
            'push_subscription_active': req.push_subscription_active,
        }
    )

    if degraded:
        _f34_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'device_id': req.device_id,
                'last_sync_cursor': req.last_sync_cursor,
                'next_sync_cursor': next_sync_cursor,
                'applied_ids': applied_ids,
                'conflict_ids': conflict_ids,
                'applied_count': len(applied_ids),
                'conflict_count': len(conflict_ids),
                'lighthouse_pwa_score': req.lighthouse_pwa_score,
                'sla_lighthouse_pwa_95': sla_lighthouse_pwa_95,
                'push_subscription_active': req.push_subscription_active,
                'push_alert_dispatched': False,
                'sync_digest_sha256': sync_digest_sha256,
                'sla_within_500ms_fallback': latency_ms < 500.0,
                'mode': 'degraded_offline_queue_deferred',
            },
        }

    _f34_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'device_id': req.device_id,
            'last_sync_cursor': req.last_sync_cursor,
            'next_sync_cursor': next_sync_cursor,
            'applied_ids': applied_ids,
            'conflict_ids': conflict_ids,
            'applied_count': len(applied_ids),
            'conflict_count': len(conflict_ids),
            'lighthouse_pwa_score': req.lighthouse_pwa_score,
            'sla_lighthouse_pwa_95': sla_lighthouse_pwa_95,
            'push_subscription_active': req.push_subscription_active,
            'push_alert_dispatched': bool(req.push_subscription_active and applied_ids),
            'sync_digest_sha256': sync_digest_sha256,
            'sla_within_500ms_fallback': latency_ms < 500.0,
            'mode': 'lww_offline_sync_push_active',
        },
    }
