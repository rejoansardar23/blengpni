"""R08-F69: Branching Tree-Chat & Forkable Team Threads domain service."""

from __future__ import annotations

import hashlib
import json
import time
from collections import deque
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from collaboration.treechat.branching_tree_chat_schema import (
    TreeChatNode,
    TreeChatRequest,
)

FEATURE_ID = 'R08-F69'
EVENT_TYPE = 'com.kestrel.r08.branching_tree_chat_forkable_team_threads.v1'

_f69_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f69_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f69_degraded: set[str] = set()


class InheritedAclRequiredError(PermissionError):
    """Raised when a forked tree-chat thread disables inherited ACL enforcement."""


class TreeChatCycleError(ValueError):
    """Raised when tree-chat nodes contain duplicates, unknown parents, or cycles."""


def check_f69_rate_limit(tenant_id: str) -> bool:
    return _f69_rate_limiter.allow(tenant_id)


def _topological_sort_nodes(nodes: list[TreeChatNode]) -> list[str]:
    node_ids: set[str] = set()
    for node in nodes:
        if node.node_id in node_ids:
            raise TreeChatCycleError(f'Duplicate node_id detected: {node.node_id}')
        node_ids.add(node.node_id)

    children: dict[str, list[str]] = {nid: [] for nid in node_ids}
    in_degree: dict[str, int] = {nid: 0 for nid in node_ids}

    for node in nodes:
        if node.parent_id is not None:
            if node.parent_id not in node_ids:
                raise TreeChatCycleError(f'Node {node.node_id} references unknown parent_id: {node.parent_id}')
            children[node.parent_id].append(node.node_id)
            in_degree[node.node_id] += 1

    queue: deque[str] = deque(node.node_id for node in nodes if in_degree[node.node_id] == 0)
    topo_order: list[str] = []

    while queue:
        current = queue.popleft()
        topo_order.append(current)
        for child_id in children[current]:
            in_degree[child_id] -= 1
            if in_degree[child_id] == 0:
                queue.append(child_id)

    if len(topo_order) != len(nodes):
        raise TreeChatCycleError('Cycle detected in tree-chat DAG')

    return topo_order


def evaluate_tree_chat(tenant_id: str, req: TreeChatRequest) -> dict[str, Any]:
    started = time.perf_counter()
    if not req.inherited_acl:
        raise InheritedAclRequiredError('Forked team threads must inherit parent ACL (inherited_acl=True)')

    topological_order = _topological_sort_nodes(req.nodes)
    degraded = bool(req.simulate_degraded) or (tenant_id in _f69_degraded) or _f69_circuit.is_open(tenant_id)
    node_count = len(req.nodes)
    sla_under_50ms_switch = req.branch_switch_ms < 50.0
    tree_sha256 = hashlib.sha256(
        json.dumps(
            {
                'tenant_id': tenant_id,
                'thread_slug': req.thread_slug,
                'nodes': [node.model_dump() for node in req.nodes],
                'topological_order': topological_order,
            },
            sort_keys=True,
            separators=(',', ':'),
        ).encode('utf-8')
    ).hexdigest()

    if degraded:
        _f69_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'thread_slug': req.thread_slug,
                'node_count': node_count,
                'topological_order': topological_order,
                'branch_switch_ms': req.branch_switch_ms,
                'sla_under_50ms_switch': sla_under_50ms_switch,
                'inherited_acl': True,
                'tree_sha256': tree_sha256,
                'mode': 'degraded_linear_view',
            },
        }

    _f69_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'thread_slug': req.thread_slug,
            'node_count': node_count,
            'topological_order': topological_order,
            'branch_switch_ms': req.branch_switch_ms,
            'sla_under_50ms_switch': sla_under_50ms_switch,
            'inherited_acl': True,
            'tree_sha256': tree_sha256,
            'mode': 'kv_cached_tree_dag',
        },
    }
