"""R08-F57: Scoped Project Memory Capsules domain service with token-budget ranker."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from memory.capsules.scoped_project_memory_capsules_schema import MemoryCapsuleRequest

FEATURE_ID = 'R08-F57'
EVENT_TYPE = 'com.kestrel.r08.scoped_project_memory_capsules_shareable_context.v1'

_f57_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f57_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f57_degraded: set[str] = set()


class TokenBudgetTooSmallError(ValueError):
    """Raised when token_budget cannot fit any ranked capsule fact or is below minimum."""


class CapsuleAclUnboundError(PermissionError):
    """Raised when a shareable memory capsule is not bound to R22 ACLs."""


def check_f57_rate_limit(tenant_id: str) -> bool:
    return _f57_rate_limiter.allow(tenant_id)


def evaluate_memory_capsule(tenant_id: str, req: MemoryCapsuleRequest) -> dict[str, Any]:
    started = time.perf_counter()
    if not req.acl_bound:
        raise CapsuleAclUnboundError('Memory capsules must be bound to R22 ACLs (acl_bound=True)')
    if req.token_budget < 64:
        raise TokenBudgetTooSmallError(f'token_budget {req.token_budget} must be >= 64')

    ranked = sorted(req.facts, key=lambda f: (-f.relevance_score, f.fact_id))
    selected_ids: list[str] = []
    tokens_used = 0
    tokens_dropped = 0
    for fact in ranked:
        if tokens_used + fact.token_cost <= req.token_budget:
            selected_ids.append(fact.fact_id)
            tokens_used += fact.token_cost
        else:
            tokens_dropped += fact.token_cost

    if not selected_ids:
        raise TokenBudgetTooSmallError('token_budget is too small to fit even the highest-ranked fact')

    degraded = bool(req.simulate_degraded) or (tenant_id in _f57_degraded) or _f57_circuit.is_open(tenant_id)
    capsule_sha256 = hashlib.sha256(
        json.dumps(
            {
                'tenant_id': tenant_id,
                'project_slug': req.project_slug,
                'selected_fact_ids': selected_ids,
                'tokens_used': tokens_used,
            },
            sort_keys=True,
            separators=(',', ':'),
        ).encode('utf-8')
    ).hexdigest()

    if degraded:
        _f57_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'project_slug': req.project_slug,
                'selected_fact_ids': selected_ids,
                'tokens_used': tokens_used,
                'tokens_dropped': tokens_dropped,
                'acl_bound': True,
                'capsule_sha256': capsule_sha256,
                'mode': 'degraded_top_k_static_pack',
            },
        }

    _f57_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'project_slug': req.project_slug,
            'selected_fact_ids': selected_ids,
            'tokens_used': tokens_used,
            'tokens_dropped': tokens_dropped,
            'acl_bound': True,
            'capsule_sha256': capsule_sha256,
            'mode': 'ranked_token_budget_capsule',
        },
    }
