"""R08-F60: Governed Knowledge-Base Freshness & Connector UI domain service."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from rag.freshness.governed_kb_freshness_connector_schema import KbFreshnessRequest

FEATURE_ID = 'R08-F60'
EVENT_TYPE = 'com.kestrel.r08.governed_knowledge_base_freshness_connector_ui.v1'

_f60_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f60_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f60_degraded: set[str] = set()


class SourceAclMirrorRequiredError(PermissionError):
    """Raised when a knowledge-base connector does not enforce source ACL mirroring."""


def check_f60_rate_limit(tenant_id: str) -> bool:
    return _f60_rate_limiter.allow(tenant_id)


def evaluate_kb_freshness(tenant_id: str, req: KbFreshnessRequest) -> dict[str, Any]:
    started = time.perf_counter()
    if not req.source_acl_mirrored:
        raise SourceAclMirrorRequiredError(
            f'Connector {req.connector_type!r} for {req.kb_name!r} must mirror source ACLs'
        )

    degraded = bool(req.simulate_degraded) or (tenant_id in _f60_degraded) or _f60_circuit.is_open(tenant_id)
    sla_within_15min_freshness = req.staleness_minutes < 15.0
    freshness_status = 'fresh' if sla_within_15min_freshness else 'stale_alert'
    connector_sync_sha256 = hashlib.sha256(
        json.dumps(
            {
                'tenant_id': tenant_id,
                'connector_type': req.connector_type,
                'kb_name': req.kb_name,
                'staleness_minutes': req.staleness_minutes,
                'indexed_docs': req.indexed_docs,
                'source_acl_mirrored': req.source_acl_mirrored,
            },
            sort_keys=True,
            separators=(',', ':'),
        ).encode('utf-8')
    ).hexdigest()

    if degraded:
        _f60_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'connector_type': req.connector_type,
                'kb_name': req.kb_name,
                'staleness_minutes': req.staleness_minutes,
                'indexed_docs': req.indexed_docs,
                'sla_within_15min_freshness': sla_within_15min_freshness,
                'freshness_status': freshness_status,
                'source_acl_mirrored': req.source_acl_mirrored,
                'connector_sync_sha256': connector_sync_sha256,
                'mode': 'degraded_cached_index',
            },
        }

    _f60_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'connector_type': req.connector_type,
            'kb_name': req.kb_name,
            'staleness_minutes': req.staleness_minutes,
            'indexed_docs': req.indexed_docs,
            'sla_within_15min_freshness': sla_within_15min_freshness,
            'freshness_status': freshness_status,
            'source_acl_mirrored': req.source_acl_mirrored,
            'connector_sync_sha256': connector_sync_sha256,
            'mode': 'live_connector_synced',
        },
    }
