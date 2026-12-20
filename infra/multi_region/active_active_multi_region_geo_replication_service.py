"""R08-F36: Geo-DNS tenant home-region shard directory & residency-locked replication."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from infra.multi_region.active_active_multi_region_geo_replication_schema import (
    GeoReplicationRequest,
)

FEATURE_ID = 'R08-F36'
EVENT_TYPE = 'com.kestrel.r08.active_active_multi_region_geo_replication.v1'

_f36_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f36_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f36_degraded: set[str] = set()


class ResidencyLockViolationError(ValueError):
    """Raised when residency_locked=True and a replica region leaves the tenant home region."""


def check_f36_rate_limit(tenant_id: str) -> bool:
    return _f36_rate_limiter.allow(tenant_id)


def evaluate_geo_replication(tenant_id: str, req: GeoReplicationRequest) -> dict[str, Any]:
    started = time.perf_counter()
    unique_replicas = sorted(set(req.replica_regions))
    if req.residency_locked and any(r != req.home_region for r in unique_replicas):
        raise ResidencyLockViolationError(
            f'Residency lock prevents replication outside home region {req.home_region}: {unique_replicas}'
        )

    degraded = bool(req.simulate_degraded) or (tenant_id in _f36_degraded) or _f36_circuit.is_open(tenant_id)
    routing_table_sha256 = hashlib.sha256(
        json.dumps(
            {
                'tenant_id': tenant_id,
                'home_region': req.home_region,
                'replica_regions': unique_replicas,
                'residency_locked': req.residency_locked,
            },
            sort_keys=True,
            separators=(',', ':'),
        ).encode('utf-8')
    ).hexdigest()
    sla_within_80ms_ttfb = req.edge_ttfb_ms < 80.0

    if degraded:
        _f36_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'home_region': req.home_region,
                'active_regions': [req.home_region],
                'residency_locked': req.residency_locked,
                'sla_within_80ms_ttfb': sla_within_80ms_ttfb,
                'routing_table_sha256': routing_table_sha256,
                'mode': 'degraded_single_home_region_pin',
            },
        }

    _f36_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'home_region': req.home_region,
            'active_regions': unique_replicas,
            'residency_locked': req.residency_locked,
            'sla_within_80ms_ttfb': sla_within_80ms_ttfb,
            'routing_table_sha256': routing_table_sha256,
            'mode': 'active_active_geo_dns_replicated',
        },
    }
