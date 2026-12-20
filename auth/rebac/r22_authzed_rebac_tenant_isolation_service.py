"""R08-F09: R22 Authzed ReBAC & Tenant Isolation deterministic evaluation service.

Implements:
- Zanzibar-style ReBAC tuple evaluation strictly scoped to `tenant_id`
- Cross-tenant tuple filtering and `cross_tenant_blocked` accounting
- Relation hierarchy (`owner` > `editor` > `member` > `viewer`) mapped to permissions
- Fail-closed degraded mode (`allowed=False`)
- Deterministic SHA-256 `next_zed_token` generation
- Per-tenant circuit breaker & token-bucket rate limiting (zero cross-tenant state bleed)
- Server-measured `time.perf_counter()` execution latency
"""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from auth.rebac.r22_authzed_rebac_tenant_isolation_schema import (
    RebacCheckRequest,
    RebacCheckUpdateRequest,
    RebacTuple,
)

FEATURE_ID = 'R08-F09'
EVENT_TYPE = 'com.kestrel.r08.r22_authzed_rebac_tenant_isolation.v1'
SLA_AVAILABILITY = 99.95

_RELATION_PERMISSIONS: dict[str, frozenset[str]] = {
    'owner': frozenset({'admin', 'delete', 'write', 'read'}),
    'editor': frozenset({'delete', 'write', 'read'}),
    'member': frozenset({'write', 'read'}),
    'viewer': frozenset({'read'}),
}

_RELATION_RANK: dict[str, int] = {
    'owner': 4,
    'editor': 3,
    'member': 2,
    'viewer': 1,
}

_circuit_breaker = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)


def reset_f09_runtime_guards() -> None:
    """Reset per-tenant guards (for isolated test suites)."""
    _circuit_breaker._failures.clear()
    _circuit_breaker._opened_at.clear()
    _rate_limiter._buckets.clear()


def check_f09_rate_limit(tenant_id: str) -> bool:
    return _rate_limiter.allow(tenant_id)


def _compute_next_zed_token(
    *,
    tenant_id: str,
    subject_id: str,
    resource_type: str,
    resource_id: str,
    permission: str,
    previous_zed_token: str | None,
    in_tenant_tuples: list[RebacTuple],
) -> str:
    canonical_tuples = sorted(
        (t.object_type, t.object_id, t.relation, t.subject_id, t.subject_tenant_id) for t in in_tenant_tuples
    )
    payload = {
        'tenant_id': tenant_id,
        'subject_id': subject_id,
        'resource_type': resource_type,
        'resource_id': resource_id,
        'permission': permission,
        'previous_zed_token': previous_zed_token or '',
        'tuples': canonical_tuples,
    }
    raw = json.dumps(payload, sort_keys=True, separators=(',', ':')).encode('utf-8')
    return hashlib.sha256(raw).hexdigest()


def evaluate_rebac_check(
    *,
    tenant_id: str,
    req: RebacCheckRequest | RebacCheckUpdateRequest,
    subject_id: str,
    resource_type: str,
    resource_id: str,
) -> tuple[dict[str, Any], bool, float]:
    """Evaluate Zanzibar relationship tuples strictly within `tenant_id`.

    Returns `(result_dict, degraded, latency_ms)`.
    Fails closed (`allowed=False`) whenever degraded mode is active or the tenant circuit breaker is open.
    """
    t0 = time.perf_counter()

    in_tenant_tuples: list[RebacTuple] = []
    cross_tenant_blocked = 0
    for tup in req.tuples:
        if tup.subject_tenant_id != tenant_id:
            cross_tenant_blocked += 1
            continue
        in_tenant_tuples.append(tup)

    next_zed_token = _compute_next_zed_token(
        tenant_id=tenant_id,
        subject_id=subject_id,
        resource_type=resource_type,
        resource_id=resource_id,
        permission=req.permission,
        previous_zed_token=req.zed_token,
        in_tenant_tuples=in_tenant_tuples,
    )

    degraded = bool(req.simulate_degraded) or _circuit_breaker.is_open(tenant_id)
    if degraded:
        _circuit_breaker.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        return (
            {
                'feature_id': FEATURE_ID,
                'tenant_id': tenant_id,
                'subject_id': subject_id,
                'permission': req.permission,
                'resource_type': resource_type,
                'resource_id': resource_id,
                'allowed': False,
                'matched_relations': [],
                'in_tenant_tuples_evaluated': len(in_tenant_tuples),
                'cross_tenant_blocked': cross_tenant_blocked,
                'previous_zed_token': req.zed_token,
                'next_zed_token': next_zed_token,
                'mode': 'degraded_fail_closed',
                'sla_availability': SLA_AVAILABILITY,
            },
            True,
            latency_ms,
        )

    matched_set = {
        tup.relation
        for tup in in_tenant_tuples
        if tup.object_type == resource_type and tup.object_id == resource_id and tup.subject_id == subject_id
    }
    matched_relations = sorted(matched_set, key=lambda rel: _RELATION_RANK.get(rel, 0), reverse=True)
    allowed = any(req.permission in _RELATION_PERMISSIONS.get(rel, frozenset()) for rel in matched_relations)

    _circuit_breaker.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)

    return (
        {
            'feature_id': FEATURE_ID,
            'tenant_id': tenant_id,
            'subject_id': subject_id,
            'permission': req.permission,
            'resource_type': resource_type,
            'resource_id': resource_id,
            'allowed': allowed,
            'matched_relations': matched_relations,
            'in_tenant_tuples_evaluated': len(in_tenant_tuples),
            'cross_tenant_blocked': cross_tenant_blocked,
            'previous_zed_token': req.zed_token,
            'next_zed_token': next_zed_token,
            'mode': 'zanzibar_active',
            'sla_availability': SLA_AVAILABILITY,
        },
        False,
        latency_ms,
    )
