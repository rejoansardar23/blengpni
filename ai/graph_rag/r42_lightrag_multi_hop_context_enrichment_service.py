"""R08-F28: Domain logic for R42 LightRAG Multi-Hop Context Enrichment."""

from __future__ import annotations

import hashlib
import time
from collections import defaultdict, deque
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from ai.graph_rag.r42_lightrag_multi_hop_context_enrichment_schema import (
    LightRagQueryRequest,
)

FEATURE_ID = 'R08-F28'
EVENT_TYPE = 'com.kestrel.r08.r42_lightrag_multi_hop_context_enrichment.v1'

_f28_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f28_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_degraded_tenants: set[str] = set()


def check_f28_rate_limit(tenant_id: str) -> bool:
    return _f28_rate_limiter.allow(tenant_id)


def evaluate_lightrag_enrichment(tenant_id: str, req: LightRagQueryRequest) -> dict[str, Any]:
    started = time.perf_counter()
    degraded = bool(req.simulate_degraded) or (tenant_id in _degraded_tenants) or _f28_circuit.is_open(tenant_id)
    effective_hops = 1 if degraded else req.max_hops

    adjacency: dict[str, list[tuple[str, str, float]]] = defaultdict(list)
    for edge in req.edges:
        adjacency[edge.source].append((edge.target, edge.relation, edge.weight))
    for neighbors in adjacency.values():
        neighbors.sort(key=lambda item: (item[0], item[1], item[2]))

    visited: set[str] = {req.seed_entity}
    hop_distances: dict[str, int] = {}
    queue: deque[tuple[str, int]] = deque([(req.seed_entity, 0)])
    traversed_edges: list[str] = []

    while queue:
        current, depth = queue.popleft()
        if depth >= effective_hops:
            continue
        for target, relation, weight in adjacency.get(current, ()):
            traversed_edges.append(f'{current}|{relation}|{target}|{weight}')
            if target not in visited:
                visited.add(target)
                hop_distances[target] = depth + 1
                queue.append((target, depth + 1))

    reachable_entities = sorted(hop_distances.keys())
    traversed_edge_count = len(traversed_edges)
    canonical_edges = '|'.join(sorted(traversed_edges))
    digest_input = f'{tenant_id}:{req.seed_entity}:{effective_hops}:{"|".join(reachable_entities)}:{canonical_edges}'
    subgraph_sha256 = hashlib.sha256(digest_input.encode('utf-8')).hexdigest()

    if degraded:
        _f28_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'seed_entity': req.seed_entity,
                'requested_max_hops': req.max_hops,
                'effective_hops': effective_hops,
                'reachable_entities': reachable_entities,
                'hop_distances': hop_distances,
                'traversed_edge_count': traversed_edge_count,
                'subgraph_sha256': subgraph_sha256,
                'sla_within_200ms_budget': latency_ms < 200.0,
                'mode': 'degraded_single_hop_bfs',
            },
        }

    _f28_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'seed_entity': req.seed_entity,
            'requested_max_hops': req.max_hops,
            'effective_hops': effective_hops,
            'reachable_entities': reachable_entities,
            'hop_distances': hop_distances,
            'traversed_edge_count': traversed_edge_count,
            'subgraph_sha256': subgraph_sha256,
            'sla_within_200ms_budget': latency_ms < 200.0,
            'mode': 'lightrag_multihop_bfs_active',
        },
    }
