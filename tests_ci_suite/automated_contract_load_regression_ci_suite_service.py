"""R08-F15: Automated Contract, Load & Regression CI Suite service.

Evaluates schema drift, IDOR fuzzing pass rate, and P95 load budgets deterministically.
"""

from __future__ import annotations

import hashlib
import hmac
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from tests_ci_suite.automated_contract_load_regression_ci_suite_schema import (
    CiQualitySnapshotRequest,
    CiQualitySnapshotUpdateRequest,
)

FEATURE_ID = 'R08-F15'
EVENT_TYPE = 'com.kestrel.r08.automated_contract_load_regression_ci_suite.v1'
SLA_PIPELINE_MINUTES = 8.0

_circuit_breaker = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)


def reset_f15_runtime_guards() -> None:
    _circuit_breaker._failures.clear()
    _circuit_breaker._opened_at.clear()
    _rate_limiter._buckets.clear()


def check_f15_rate_limit(tenant_id: str) -> bool:
    return _rate_limiter.allow(tenant_id)


def evaluate_ci_snapshot(
    *,
    tenant_id: str,
    pipeline_id: str,
    req: CiQualitySnapshotRequest | CiQualitySnapshotUpdateRequest,
) -> tuple[dict[str, Any], bool, float]:
    t0 = time.perf_counter()
    degraded = bool(req.simulate_degraded) or _circuit_breaker.is_open(tenant_id)

    if degraded:
        _circuit_breaker.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        return (
            {
                'feature_id': FEATURE_ID,
                'pipeline_id': pipeline_id,
                'gate_passed': False,
                'drift_detected': [],
                'idor_failures_total': 0,
                'load_regressions': [],
                'runtime_within_sla': req.runtime_minutes <= SLA_PIPELINE_MINUTES,
                'mode': 'degraded_fail_closed',
                'sla_pipeline_minutes': SLA_PIPELINE_MINUTES,
            },
            True,
            latency_ms,
        )

    drift_detected: list[str] = []
    load_regressions: list[str] = []
    idor_failures_total = 0
    for c in req.checks:
        if not hmac.compare_digest(c.baseline_schema_hash, c.candidate_schema_hash):
            drift_detected.append(c.contract_id)
        if c.p95_latency_ms > c.p95_budget_ms:
            load_regressions.append(c.contract_id)
        idor_failures_total += c.idor_failures

    runtime_ok = req.runtime_minutes <= SLA_PIPELINE_MINUTES
    gate_passed = (not drift_detected) and (not load_regressions) and idor_failures_total == 0 and runtime_ok

    _circuit_breaker.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    return (
        {
            'feature_id': FEATURE_ID,
            'pipeline_id': pipeline_id,
            'gate_passed': gate_passed,
            'drift_detected': drift_detected,
            'idor_failures_total': idor_failures_total,
            'load_regressions': load_regressions,
            'runtime_within_sla': runtime_ok,
            'snapshot_digest_sha256': hashlib.sha256(
                f'{tenant_id}|{pipeline_id}|{gate_passed}|{len(req.checks)}'.encode()
            ).hexdigest(),
            'mode': 'ci_quality_gate_active',
            'sla_pipeline_minutes': SLA_PIPELINE_MINUTES,
        },
        False,
        latency_ms,
    )
