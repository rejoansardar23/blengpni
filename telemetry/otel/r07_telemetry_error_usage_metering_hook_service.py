"""R08-F11: R07 Telemetry, Error & Usage Metering Hook service.

Implements:
- Head + tail-based adaptive sampling preserving 100% of error, high-latency, and cost-anomaly traces
- Deterministic SHA-256 window fingerprint & CPU overhead telemetry
- Per-tenant circuit breaker & token-bucket rate limiter
"""

from __future__ import annotations

import hashlib
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from telemetry.otel.r07_telemetry_error_usage_metering_hook_schema import (
    TelemetryWindowRequest,
    TelemetryWindowUpdateRequest,
)

FEATURE_ID = 'R08-F11'
EVENT_TYPE = 'com.kestrel.r08.r07_telemetry_error_usage_metering_hook.v1'
SLA_CPU_OVERHEAD_PCT = 1.5

_circuit_breaker = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)


def reset_f11_runtime_guards() -> None:
    _circuit_breaker._failures.clear()
    _circuit_breaker._opened_at.clear()
    _rate_limiter._buckets.clear()


def check_f11_rate_limit(tenant_id: str) -> bool:
    return _rate_limiter.allow(tenant_id)


def _deterministic_bucket(trace_id: str) -> float:
    digest = hashlib.sha256(trace_id.encode('utf-8')).digest()
    return int.from_bytes(digest[:4], 'big') / 0xFFFFFFFF


def evaluate_telemetry_window(
    *,
    tenant_id: str,
    window_label: str,
    req: TelemetryWindowRequest | TelemetryWindowUpdateRequest,
) -> tuple[dict[str, Any], bool, float]:
    t0 = time.perf_counter()
    degraded = bool(req.simulate_degraded) or _circuit_breaker.is_open(tenant_id)

    if degraded:
        _circuit_breaker.record_failure(tenant_id)
        error_ids = [s.trace_id for s in req.spans if s.is_error]
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        return (
            {
                'feature_id': FEATURE_ID,
                'window_label': window_label,
                'retained_trace_ids': error_ids,
                'error_retained_count': len(error_ids),
                'total_spans': len(req.spans),
                'total_cost_usd': round(sum(s.cost_usd for s in req.spans), 6),
                'mode': 'degraded_error_only',
                'sla_cpu_overhead_pct': SLA_CPU_OVERHEAD_PCT,
            },
            True,
            latency_ms,
        )

    retained: list[str] = []
    error_count = 0
    high_latency_count = 0
    cost_anomaly_count = 0
    for s in req.spans:
        keep_reason = False
        if s.is_error:
            error_count += 1
            keep_reason = True
        if s.latency_ms >= req.high_latency_threshold_ms:
            high_latency_count += 1
            keep_reason = True
        if s.cost_usd >= req.cost_anomaly_threshold_usd:
            cost_anomaly_count += 1
            keep_reason = True
        if keep_reason or _deterministic_bucket(s.trace_id) <= req.head_sample_rate:
            retained.append(s.trace_id)

    _circuit_breaker.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    return (
        {
            'feature_id': FEATURE_ID,
            'window_label': window_label,
            'retained_trace_ids': retained,
            'error_retained_count': error_count,
            'high_latency_retained_count': high_latency_count,
            'cost_anomaly_retained_count': cost_anomaly_count,
            'total_spans': len(req.spans),
            'total_cost_usd': round(sum(s.cost_usd for s in req.spans), 6),
            'window_digest_sha256': hashlib.sha256(
                f'{tenant_id}|{window_label}|{"|".join(sorted(retained))}'.encode()
            ).hexdigest(),
            'mode': 'adaptive_head_tail',
            'sla_cpu_overhead_pct': SLA_CPU_OVERHEAD_PCT,
        },
        False,
        latency_ms,
    )
