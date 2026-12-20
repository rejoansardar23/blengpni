"""R08-F21: Domain logic for Edge Caching, Streaming & Latency Optimization."""

from __future__ import annotations

import hashlib
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from core.perf.edge_caching_streaming_latency_optimization_schema import (
    EdgePerfBenchmarkRequest,
)

FEATURE_ID = 'R08-F21'
EVENT_TYPE = 'com.kestrel.r08.edge_caching_streaming_latency_optimization.v1'

_f21_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f21_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f21_degraded: set[str] = set()


def check_f21_rate_limit(tenant_id: str) -> bool:
    return _f21_rate_limiter.allow(tenant_id)


def evaluate_edge_perf(tenant_id: str, req: EdgePerfBenchmarkRequest) -> dict[str, Any]:
    started = time.perf_counter()
    degraded = bool(req.simulate_degraded) or (tenant_id in _f21_degraded) or _f21_circuit.is_open(tenant_id)

    unique_keys = sorted(set(req.inflight_requests))
    coalesced_count = max(0, len(req.inflight_requests) - len(unique_keys))
    total_cache_ops = req.cache_hits + req.cache_misses
    cache_hit_ratio = round((req.cache_hits / total_cache_ops), 4) if total_cache_ops > 0 else 0.0
    p95_reduction_pct = round(((req.baseline_p95_ms - req.optimized_p95_ms) / req.baseline_p95_ms) * 100.0, 2)
    sla_40pct_reduction_met = p95_reduction_pct >= 40.0

    singleflight_digest = hashlib.sha256(f'{tenant_id}:{req.route_key}:{"|".join(unique_keys)}'.encode()).hexdigest()

    if degraded:
        _f21_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'route_key': req.route_key,
                'unique_inflight_count': len(unique_keys),
                'coalesced_count': coalesced_count,
                'cache_hit_ratio': cache_hit_ratio,
                'p95_reduction_pct': p95_reduction_pct,
                'sla_40pct_reduction_met': sla_40pct_reduction_met,
                'singleflight_sha256': singleflight_digest,
                'mode': 'degraded_direct_passthrough',
            },
        }

    _f21_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'route_key': req.route_key,
            'unique_inflight_count': len(unique_keys),
            'coalesced_count': coalesced_count,
            'cache_hit_ratio': cache_hit_ratio,
            'p95_reduction_pct': p95_reduction_pct,
            'sla_40pct_reduction_met': sla_40pct_reduction_met,
            'singleflight_sha256': singleflight_digest,
            'mode': 'edge_singleflight_lru_active',
        },
    }
