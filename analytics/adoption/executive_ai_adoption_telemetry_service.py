"""R08-F68: Executive AI Adoption & Time-Saved Telemetry UI domain service."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from analytics.adoption.executive_ai_adoption_telemetry_schema import ExecAdoptionRequest

FEATURE_ID = 'R08-F68'
EVENT_TYPE = 'com.kestrel.r08.executive_ai_adoption_time_saved_telemetry_ui.v1'

_f68_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f68_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f68_degraded: set[str] = set()


class KAnonymityViolationError(PermissionError):
    """Raised when telemetry cohort size falls below the k-anonymity floor (cohort_size < 5)."""


def check_f68_rate_limit(tenant_id: str) -> bool:
    return _f68_rate_limiter.allow(tenant_id)


def evaluate_exec_adoption(tenant_id: str, req: ExecAdoptionRequest) -> dict[str, Any]:
    started = time.perf_counter()
    if req.cohort_size < 5:
        raise KAnonymityViolationError('Cohort size must be at least 5 to satisfy k-anonymity requirements')

    degraded = bool(req.simulate_degraded) or (tenant_id in _f68_degraded) or _f68_circuit.is_open(tenant_id)
    total_hours_saved = round((req.tasks_completed * req.avg_minutes_saved_per_task) / 60.0, 2)
    hours_saved_per_user = round(total_hours_saved / max(1, req.active_users), 2)
    estimated_roi_usd = round(total_hours_saved * req.hourly_rate_usd, 2)
    telemetry_sha256 = hashlib.sha256(
        json.dumps(
            {
                'tenant_id': tenant_id,
                'org_unit': req.org_unit,
                'cohort_size': req.cohort_size,
                'active_users': req.active_users,
                'tasks_completed': req.tasks_completed,
                'avg_minutes_saved_per_task': req.avg_minutes_saved_per_task,
                'hourly_rate_usd': req.hourly_rate_usd,
                'total_hours_saved': total_hours_saved,
                'hours_saved_per_user': hours_saved_per_user,
                'estimated_roi_usd': estimated_roi_usd,
            },
            sort_keys=True,
            separators=(',', ':'),
        ).encode('utf-8')
    ).hexdigest()

    if degraded:
        _f68_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'org_unit': req.org_unit,
                'cohort_size': req.cohort_size,
                'k_anonymous': True,
                'total_hours_saved': total_hours_saved,
                'hours_saved_per_user': hours_saved_per_user,
                'estimated_roi_usd': estimated_roi_usd,
                'telemetry_sha256': telemetry_sha256,
                'mode': 'degraded_cached_rollup_fallback',
            },
        }

    _f68_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'org_unit': req.org_unit,
            'cohort_size': req.cohort_size,
            'k_anonymous': True,
            'total_hours_saved': total_hours_saved,
            'hours_saved_per_user': hours_saved_per_user,
            'estimated_roi_usd': estimated_roi_usd,
            'telemetry_sha256': telemetry_sha256,
            'mode': 'k_anonymous_live_rollup',
        },
    }
