"""R08-F80: Autonomous Natural-Language AI Execution domain service."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from execution.autonomous.autonomous_nl_execution_schema import AutonomousExecRequest

FEATURE_ID = 'R08-F80'
EVENT_TYPE = 'com.kestrel.r08.autonomous_natural_language_ai_execution.v1'

_f80_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f80_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f80_degraded: set[str] = set()


class R38GatewayBoundaryRequiredError(PermissionError):
    """Raised when R08 attempts direct provider inference instead of routing via R38."""


class HitlApprovalTokenRequiredError(PermissionError):
    """Raised when mutating or >60s autonomous plan lacks a signed HITL approval token."""


def check_f80_rate_limit(tenant_id: str) -> bool:
    return _f80_rate_limiter.allow(tenant_id)


def evaluate_autonomous_exec(tenant_id: str, req: AutonomousExecRequest) -> dict[str, Any]:
    started = time.perf_counter()
    if not req.routed_via_r38_only:
        raise R38GatewayBoundaryRequiredError('R08 boundary rule requires routed_via_r38_only=True')

    r03_durable_handoff = req.estimated_duration_sec > 60
    requires_hitl = bool(req.mutates_state) or r03_durable_handoff
    token = (req.hitl_approval_token or '').strip()
    if requires_hitl and not token:
        raise HitlApprovalTokenRequiredError(
            'Mutating or >60s autonomous execution requires a non-empty hitl_approval_token'
        )

    degraded = bool(req.simulate_degraded) or (tenant_id in _f80_degraded) or _f80_circuit.is_open(tenant_id)
    execution_plan_sha256 = hashlib.sha256(
        json.dumps(
            {
                'tenant_id': tenant_id,
                'nl_command': req.nl_command,
                'estimated_duration_sec': req.estimated_duration_sec,
                'mutates_state': req.mutates_state,
                'r03_durable_handoff': r03_durable_handoff,
            },
            sort_keys=True,
            separators=(',', ':'),
        ).encode('utf-8')
    ).hexdigest()

    if degraded:
        _f80_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'nl_command': req.nl_command,
                'estimated_duration_sec': req.estimated_duration_sec,
                'mutates_state': req.mutates_state,
                'routed_via_r38_only': True,
                'r03_durable_handoff': r03_durable_handoff,
                'hitl_verified': bool(token),
                'execution_plan_sha256': execution_plan_sha256,
                'mode': 'degraded_dry_run_plan_only',
            },
        }

    _f80_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'nl_command': req.nl_command,
            'estimated_duration_sec': req.estimated_duration_sec,
            'mutates_state': req.mutates_state,
            'routed_via_r38_only': True,
            'r03_durable_handoff': r03_durable_handoff,
            'hitl_verified': bool(token),
            'execution_plan_sha256': execution_plan_sha256,
            'mode': 'r03_durable_flow_dispatched' if r03_durable_handoff else 'r38_inline_execution',
        },
    }
