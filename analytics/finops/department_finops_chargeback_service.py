"""R08-F66: Department FinOps Chargeback & Quota Console domain service."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from analytics.finops.department_finops_chargeback_schema import FinopsChargebackRequest

FEATURE_ID = 'R08-F66'
EVENT_TYPE = 'com.kestrel.r08.department_finops_chargeback_quota_console.v1'

_f66_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f66_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f66_degraded: set[str] = set()


class TokenReconciliationMismatchError(ValueError):
    """Raised when department chargeback tokens do not 100% reconcile to total_tokens."""


def check_f66_rate_limit(tenant_id: str) -> bool:
    return _f66_rate_limiter.allow(tenant_id)


def evaluate_finops_chargeback(tenant_id: str, req: FinopsChargebackRequest) -> dict[str, Any]:
    started = time.perf_counter()
    if req.reconciled_tokens != req.total_tokens:
        raise TokenReconciliationMismatchError(
            f'reconciled_tokens ({req.reconciled_tokens}) must equal total_tokens ({req.total_tokens}) for 100% match'
        )

    degraded = bool(req.simulate_degraded) or (tenant_id in _f66_degraded) or _f66_circuit.is_open(tenant_id)
    utilization_pct = round((req.spent_usd / req.quota_usd) * 100.0, 2)
    over_quota = req.spent_usd > req.quota_usd
    chargeback_sha256 = hashlib.sha256(
        json.dumps(
            {
                'tenant_id': tenant_id,
                'department': req.department,
                'quota_usd': req.quota_usd,
                'spent_usd': req.spent_usd,
                'total_tokens': req.total_tokens,
            },
            sort_keys=True,
            separators=(',', ':'),
        ).encode('utf-8')
    ).hexdigest()

    if degraded:
        _f66_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'department': req.department,
                'utilization_pct': utilization_pct,
                'over_quota': over_quota,
                'reconciliation_pct': 100.0,
                'chargeback_sha256': chargeback_sha256,
                'mode': 'degraded_hourly_reconcile_snapshot',
            },
        }

    _f66_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'department': req.department,
            'utilization_pct': utilization_pct,
            'over_quota': over_quota,
            'reconciliation_pct': 100.0,
            'chargeback_sha256': chargeback_sha256,
            'mode': 'cfo_finops_ledger_verified',
        },
    }
