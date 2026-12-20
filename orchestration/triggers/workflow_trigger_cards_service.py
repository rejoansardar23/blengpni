"""R08-F71: R03 Workflow Trigger Cards & Live Run Monitor domain service."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from orchestration.triggers.workflow_trigger_cards_schema import WorkflowTriggerRequest

FEATURE_ID = 'R08-F71'
EVENT_TYPE = 'com.kestrel.r08.r03_workflow_trigger_cards_live_run_monitor.v1'

_f71_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f71_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f71_degraded: set[str] = set()


class WorkflowExecScopeRequiredError(PermissionError):
    """Raised when R03 workflow trigger lacks verified R22 execution scope."""


def check_f71_rate_limit(tenant_id: str) -> bool:
    return _f71_rate_limiter.allow(tenant_id)


def evaluate_workflow_trigger(tenant_id: str, req: WorkflowTriggerRequest) -> dict[str, Any]:
    started = time.perf_counter()
    if not req.r22_exec_scope_verified:
        raise WorkflowExecScopeRequiredError('R03 workflow execution requires r22_exec_scope_verified=True')

    degraded = bool(req.simulate_degraded) or (tenant_id in _f71_degraded) or _f71_circuit.is_open(tenant_id)
    sla_under_500ms_trigger = req.trigger_feedback_ms < 500.0
    workflow_run_sha256 = hashlib.sha256(
        json.dumps(
            {
                'tenant_id': tenant_id,
                'workflow_slug': req.workflow_slug,
                'trigger_feedback_ms': req.trigger_feedback_ms,
            },
            sort_keys=True,
            separators=(',', ':'),
        ).encode('utf-8')
    ).hexdigest()

    if degraded:
        _f71_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'workflow_slug': req.workflow_slug,
                'trigger_feedback_ms': req.trigger_feedback_ms,
                'sla_under_500ms_trigger': sla_under_500ms_trigger,
                'r22_exec_scope_verified': True,
                'workflow_run_sha256': workflow_run_sha256,
                'mode': 'degraded_queued_r03_webhook',
            },
        }

    _f71_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'workflow_slug': req.workflow_slug,
            'trigger_feedback_ms': req.trigger_feedback_ms,
            'sla_under_500ms_trigger': sla_under_500ms_trigger,
            'r22_exec_scope_verified': True,
            'workflow_run_sha256': workflow_run_sha256,
            'mode': 'r03_durable_trigger_dispatched',
        },
    }
