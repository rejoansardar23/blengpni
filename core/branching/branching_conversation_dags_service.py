"""R08-F07: Branching Conversation DAGs deterministic service.

Implements:
- Bounded DAG cycle validation (Kahn's topological sort -> 400 on cycle)
- Deterministic exponential backoff + SHA-256 jitter delay calculation
- Deterministic SHA-256 branch Merkle digest over topologically sorted conversation branches
- Per-tenant circuit breaker & token-bucket rate limiting (zero cross-tenant state bleed)
- Server-measured `time.perf_counter()` execution latency
"""

from __future__ import annotations

import hashlib
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
    validate_dag_acyclic,
)

from core.branching.branching_conversation_dags_schema import (
    BranchingDagRequest,
    BranchingDagUpdateRequest,
    ConversationBranchNode,
)

FEATURE_ID = 'R08-F07'
EVENT_TYPE = 'com.kestrel.r08.branching_conversation_dags.v1'
SLA_DISPATCH_LAG_MS = 1500.0

_circuit_breaker = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)


def reset_f07_runtime_guards() -> None:
    """Reset per-tenant guards (for isolated test suites)."""
    _circuit_breaker._failures.clear()
    _circuit_breaker._opened_at.clear()
    _rate_limiter._buckets.clear()


def check_f07_rate_limit(tenant_id: str) -> bool:
    return _rate_limiter.allow(tenant_id)


def _compute_backoff_delay_ms(tenant_id: str, conversation_id: str, retry_attempt: int) -> float:
    """Compute deterministic exponential backoff plus bounded SHA-256 jitter in milliseconds."""
    base_ms = 50.0 * (2**retry_attempt)
    jitter_seed = hashlib.sha256(f'{tenant_id}:{conversation_id}:{retry_attempt}'.encode()).digest()
    jitter_fraction = int.from_bytes(jitter_seed[:4], 'big') / float(0xFFFFFFFF)
    jitter_ms = round(jitter_fraction * 25.0, 3)
    return round(min(SLA_DISPATCH_LAG_MS, base_ms + jitter_ms), 3)


def _compute_branch_merkle_digest(
    *,
    tenant_id: str,
    conversation_id: str,
    topo_order: list[str],
    node_map: dict[str, ConversationBranchNode],
    edges: list[tuple[str, str]],
) -> str:
    """Compute a deterministic SHA-256 Merkle root over the topologically sorted DAG branches."""
    leaves: list[str] = []
    for nid in topo_order:
        node = node_map.get(nid)
        if node is not None:
            leaf_payload = f'{tenant_id}|{conversation_id}|{node.node_id}|{node.role}|{node.content_summary}'
        else:
            leaf_payload = f'{tenant_id}|{conversation_id}|{nid}|implicit|'
        leaves.append(hashlib.sha256(leaf_payload.encode('utf-8')).hexdigest())

    if not leaves:
        return hashlib.sha256(f'{tenant_id}|{conversation_id}|empty'.encode()).hexdigest()

    edge_tag = '|'.join(f'{parent}->{child}' for parent, child in sorted(edges))
    leaves.append(hashlib.sha256(f'edges|{edge_tag}'.encode()).hexdigest())

    level = leaves
    while len(level) > 1:
        next_level: list[str] = []
        for idx in range(0, len(level), 2):
            left = level[idx]
            right = level[idx + 1] if idx + 1 < len(level) else left
            next_level.append(hashlib.sha256(f'{left}:{right}'.encode()).hexdigest())
        level = next_level
    return level[0]


def evaluate_branching_dag(
    *,
    tenant_id: str,
    req: BranchingDagRequest | BranchingDagUpdateRequest,
    conversation_id: str,
) -> tuple[dict[str, Any], bool, float]:
    """Validate and compile a branching conversation DAG.

    Returns `(result_dict, degraded, latency_ms)`.
    Raises `ValueError('DAG_CYCLE_DETECTED')` if edges contain a cycle.
    """
    t0 = time.perf_counter()
    node_ids = [n.node_id for n in req.nodes]
    edges = [(e.parent_id, e.child_id) for e in req.edges]
    topo_order = validate_dag_acyclic(node_ids, edges)

    node_map = {n.node_id: n for n in req.nodes}
    merkle_digest = _compute_branch_merkle_digest(
        tenant_id=tenant_id,
        conversation_id=conversation_id,
        topo_order=topo_order,
        node_map=node_map,
        edges=edges,
    )
    backoff_delay_ms = _compute_backoff_delay_ms(tenant_id, conversation_id, req.retry_attempt)

    parent_ids = {p for p, _ in edges}
    child_ids = {c for _, c in edges}
    root_nodes = [nid for nid in topo_order if nid not in child_ids]
    leaf_nodes = [nid for nid in topo_order if nid not in parent_ids]

    degraded = bool(req.simulate_degraded) or _circuit_breaker.is_open(tenant_id)
    if degraded:
        _circuit_breaker.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        return (
            {
                'feature_id': FEATURE_ID,
                'conversation_id': conversation_id,
                'node_count': len(topo_order),
                'edge_count': len(edges),
                'topological_order': topo_order,
                'root_nodes': root_nodes,
                'leaf_nodes': leaf_nodes,
                'branch_merkle_digest': merkle_digest,
                'retry_attempt': req.retry_attempt,
                'backoff_delay_ms': backoff_delay_ms,
                'mode': 'degraded_fallback',
                'sla_dispatch_lag_ms': SLA_DISPATCH_LAG_MS,
            },
            True,
            latency_ms,
        )

    _circuit_breaker.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    return (
        {
            'feature_id': FEATURE_ID,
            'conversation_id': conversation_id,
            'node_count': len(topo_order),
            'edge_count': len(edges),
            'topological_order': topo_order,
            'root_nodes': root_nodes,
            'leaf_nodes': leaf_nodes,
            'branch_merkle_digest': merkle_digest,
            'retry_attempt': req.retry_attempt,
            'backoff_delay_ms': backoff_delay_ms,
            'mode': 'dag_active',
            'sla_dispatch_lag_ms': SLA_DISPATCH_LAG_MS,
        },
        False,
        latency_ms,
    )
