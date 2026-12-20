"""R08-F12: Typed MCP Server & Tool-Schema Contract service.

Implements:
- Capability token enforcement (missing required capability raises ValueError('MCP_CAPABILITY_DENIED'))
- HITL approval state machine (approved / pending_hitl / rejected_degraded)
- Deterministic SHA-256 contract digest over tool schema, capabilities, arguments, and approval state
- Per-tenant circuit breaker and token-bucket rate limiter
- Server-measured `time.perf_counter()` latency (SLA proxy overhead < 8.0ms)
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

from api.mcp.typed_mcp_server_tool_schema_contract_schema import (
    McpToolInvocationRequest,
    McpToolInvocationUpdateRequest,
)

FEATURE_ID = 'R08-F12'
EVENT_TYPE = 'com.kestrel.r08.typed_mcp_server_tool_schema_contract.v1'
SLA_PROXY_OVERHEAD_MS = 8.0

_circuit_breaker = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)


def reset_f12_runtime_guards() -> None:
    _circuit_breaker._failures.clear()
    _circuit_breaker._opened_at.clear()
    _rate_limiter._buckets.clear()


def check_f12_rate_limit(tenant_id: str) -> bool:
    return _rate_limiter.allow(tenant_id)


def _compute_contract_digest(
    *,
    tenant_id: str,
    tool_name: str,
    schema_version: str,
    required_capabilities: list[str],
    granted_capabilities: list[str],
    arguments: dict[str, str | int | float | bool],
    approval_state: str,
) -> str:
    canonical = json.dumps(
        {
            'tenant_id': tenant_id,
            'tool_name': tool_name,
            'schema_version': schema_version,
            'required_capabilities': required_capabilities,
            'granted_capabilities': granted_capabilities,
            'arguments': arguments,
            'approval_state': approval_state,
        },
        sort_keys=True,
        separators=(',', ':'),
    )
    return hashlib.sha256(canonical.encode('utf-8')).hexdigest()


def evaluate_mcp_tool_invocation(
    *,
    tenant_id: str,
    tool_name: str,
    schema_version: str,
    req: McpToolInvocationRequest | McpToolInvocationUpdateRequest,
) -> tuple[dict[str, Any], bool, float]:
    """Validate capability tokens, evaluate HITL state machine, and sign MCP contract digest."""
    t0 = time.perf_counter()
    required_caps = sorted({cap.strip().lower() for cap in req.required_capabilities if cap.strip()})
    granted_caps = sorted({cap.strip().lower() for cap in req.granted_capabilities if cap.strip()})

    missing_caps = sorted(set(required_caps) - set(granted_caps))
    if missing_caps:
        raise ValueError('MCP_CAPABILITY_DENIED')

    degraded = bool(req.simulate_degraded) or _circuit_breaker.is_open(tenant_id)
    if degraded:
        _circuit_breaker.record_failure(tenant_id)
        approval_state = 'rejected_degraded'
        digest = _compute_contract_digest(
            tenant_id=tenant_id,
            tool_name=tool_name,
            schema_version=schema_version,
            required_capabilities=required_caps,
            granted_capabilities=granted_caps,
            arguments=req.arguments,
            approval_state=approval_state,
        )
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        return (
            {
                'feature_id': FEATURE_ID,
                'tool_name': tool_name,
                'schema_version': schema_version,
                'approval_state': approval_state,
                'required_capabilities': required_caps,
                'granted_capabilities': granted_caps,
                'argument_keys': sorted(req.arguments.keys()),
                'contract_digest_sha256': digest,
                'mode': 'degraded_fail_closed',
                'sla_proxy_overhead_ms': SLA_PROXY_OVERHEAD_MS,
            },
            True,
            latency_ms,
        )

    approval_state = 'pending_hitl' if (req.requires_hitl_approval and not req.hitl_approved) else 'approved'
    digest = _compute_contract_digest(
        tenant_id=tenant_id,
        tool_name=tool_name,
        schema_version=schema_version,
        required_capabilities=required_caps,
        granted_capabilities=granted_caps,
        arguments=req.arguments,
        approval_state=approval_state,
    )
    _circuit_breaker.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)

    return (
        {
            'feature_id': FEATURE_ID,
            'tool_name': tool_name,
            'schema_version': schema_version,
            'approval_state': approval_state,
            'required_capabilities': required_caps,
            'granted_capabilities': granted_caps,
            'argument_keys': sorted(req.arguments.keys()),
            'contract_digest_sha256': digest,
            'mode': 'mcp_contract_enforced',
            'sla_proxy_overhead_ms': SLA_PROXY_OVERHEAD_MS,
        },
        False,
        latency_ms,
    )
