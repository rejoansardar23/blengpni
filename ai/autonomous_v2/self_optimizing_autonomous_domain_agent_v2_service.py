"""R08-F35: Domain logic for Self-Optimizing Autonomous Domain Agent v2."""

from __future__ import annotations

import hashlib
import heapq
import json
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from ai.autonomous_v2.self_optimizing_autonomous_domain_agent_v2_schema import (
    AgentPlanNode,
    AutonomousAgentRunRequest,
)

FEATURE_ID = 'R08-F35'
EVENT_TYPE = 'com.kestrel.r08.self_optimizing_autonomous_domain_agent_v2.v1'

_f35_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f35_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f35_degraded: set[str] = set()


class AgentPlanGraphError(ValueError):
    """Raised when an autonomous agent plan DAG violates structural or step constraints."""


def check_f35_rate_limit(tenant_id: str) -> bool:
    return _f35_rate_limiter.allow(tenant_id)


def _topological_sort_kahn(nodes: list[AgentPlanNode], max_steps: int) -> list[str]:
    if len(nodes) > max_steps:
        raise AgentPlanGraphError(f'Plan node count {len(nodes)} exceeds max_steps={max_steps}')

    node_map: dict[str, AgentPlanNode] = {}
    for node in nodes:
        if node.node_id in node_map:
            raise AgentPlanGraphError(f'Duplicate node_id detected: {node.node_id}')
        node_map[node.node_id] = node

    in_degree: dict[str, int] = {node_id: 0 for node_id in node_map}
    adjacency: dict[str, list[str]] = {node_id: [] for node_id in node_map}

    for node in nodes:
        seen_deps: set[str] = set()
        for dep in node.depends_on:
            if dep not in node_map:
                raise AgentPlanGraphError(f'Node {node.node_id} depends on unknown node {dep}')
            if dep in seen_deps:
                continue
            seen_deps.add(dep)
            adjacency[dep].append(node.node_id)
            in_degree[node.node_id] += 1

    ready_heap: list[str] = [node_id for node_id, deg in in_degree.items() if deg == 0]
    heapq.heapify(ready_heap)

    execution_order: list[str] = []
    while ready_heap:
        current = heapq.heappop(ready_heap)
        execution_order.append(current)
        for neighbor in sorted(adjacency[current]):
            in_degree[neighbor] -= 1
            if in_degree[neighbor] == 0:
                heapq.heappush(ready_heap, neighbor)

    if len(execution_order) != len(nodes):
        raise AgentPlanGraphError('Cycle detected in agent plan DAG')

    return execution_order


def _plan_sha256_hex(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(',', ':')).encode('utf-8')
    return hashlib.sha256(canonical).hexdigest()


def evaluate_autonomous_agent_run(tenant_id: str, req: AutonomousAgentRunRequest) -> dict[str, Any]:
    started = time.perf_counter()
    execution_order = _topological_sort_kahn(req.nodes, req.max_steps)

    degraded = bool(req.simulate_degraded) or (tenant_id in _f35_degraded) or _f35_circuit.is_open(tenant_id)

    plan_sha256 = _plan_sha256_hex(
        {
            'tenant_id': tenant_id,
            'agent_name': req.agent_name,
            'max_steps': req.max_steps,
            'execution_order': execution_order,
            'nodes': [
                {
                    'node_id': node.node_id,
                    'action': node.action,
                    'depends_on': sorted(set(node.depends_on)),
                }
                for node in sorted(req.nodes, key=lambda n: n.node_id)
            ],
        }
    )

    if degraded:
        _f35_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'agent_name': req.agent_name,
                'max_steps': req.max_steps,
                'execution_order': execution_order,
                'step_count': len(execution_order),
                'dag_acyclic': True,
                'plan_sha256': plan_sha256,
                'sla_within_1500ms_spinup': latency_ms < 1500.0,
                'sla_within_500ms_degraded_fallback': latency_ms < 500.0,
                'mode': 'degraded_human_approval_only_fallback',
            },
        }

    _f35_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'agent_name': req.agent_name,
            'max_steps': req.max_steps,
            'execution_order': execution_order,
            'step_count': len(execution_order),
            'dag_acyclic': True,
            'plan_sha256': plan_sha256,
            'sla_within_1500ms_spinup': latency_ms < 1500.0,
            'mode': 'autonomous_v2_dag_active',
        },
    }
