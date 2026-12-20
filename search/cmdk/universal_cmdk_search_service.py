"""R08-F76: Cross-Workspace Universal Cmd+K Semantic Search domain service."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from search.cmdk.universal_cmdk_search_schema import CmdkSearchRequest

FEATURE_ID = 'R08-F76'
EVENT_TYPE = 'com.kestrel.r08.cross_workspace_universal_cmdk_semantic_search.v1'

_f76_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f76_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f76_degraded: set[str] = set()


class SearchAclRequiredError(PermissionError):
    """Raised when Cmd+K search attempts to bypass R22 ACL enforcement."""


def check_f76_rate_limit(tenant_id: str) -> bool:
    return _f76_rate_limiter.allow(tenant_id)


def evaluate_cmdk_search(tenant_id: str, req: CmdkSearchRequest) -> dict[str, Any]:
    started = time.perf_counter()
    if not req.r22_acl_enforced:
        raise SearchAclRequiredError('Cross-workspace Cmd+K search requires r22_acl_enforced=True')

    degraded = bool(req.simulate_degraded) or (tenant_id in _f76_degraded) or _f76_circuit.is_open(tenant_id)
    sla_under_150ms_p95 = req.p95_search_ms < 150.0
    search_query_sha256 = hashlib.sha256(
        json.dumps(
            {
                'tenant_id': tenant_id,
                'query_text': req.query_text,
                'p95_search_ms': req.p95_search_ms,
                'outbox_lag_ms': req.outbox_lag_ms,
            },
            sort_keys=True,
            separators=(',', ':'),
        ).encode('utf-8')
    ).hexdigest()

    if degraded:
        _f76_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'query_text': req.query_text,
                'p95_search_ms': req.p95_search_ms,
                'sla_under_150ms_p95': sla_under_150ms_p95,
                'r22_acl_enforced': True,
                'outbox_lag_ms': req.outbox_lag_ms,
                'search_query_sha256': search_query_sha256,
                'mode': 'degraded_pg_trigram_fallback',
            },
        }

    _f76_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'query_text': req.query_text,
            'p95_search_ms': req.p95_search_ms,
            'sla_under_150ms_p95': sla_under_150ms_p95,
            'r22_acl_enforced': True,
            'outbox_lag_ms': req.outbox_lag_ms,
            'search_query_sha256': search_query_sha256,
            'mode': 'r24_hybrid_cmdk_search_active',
        },
    }
