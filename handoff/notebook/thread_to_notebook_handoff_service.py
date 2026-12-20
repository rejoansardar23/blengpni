"""R08-F62: One-Click Thread-to-R41 Deep Notebook Handoff domain service."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from handoff.notebook.thread_to_notebook_handoff_schema import NotebookHandoffRequest

FEATURE_ID = 'R08-F62'
EVENT_TYPE = 'com.kestrel.r08.one_click_thread_to_r41_deep_notebook_handoff.v1'

_f62_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f62_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f62_degraded: set[str] = set()


class AclPreservationRequiredError(PermissionError):
    """Raised when a thread-to-notebook handoff does not preserve R22 ACLs."""


def check_f62_rate_limit(tenant_id: str) -> bool:
    return _f62_rate_limiter.allow(tenant_id)


def evaluate_notebook_handoff(tenant_id: str, req: NotebookHandoffRequest) -> dict[str, Any]:
    started = time.perf_counter()
    if not req.acl_preserved:
        raise AclPreservationRequiredError('R22 ACL preservation is required for R41 handoff (acl_preserved=True)')

    degraded = bool(req.simulate_degraded) or (tenant_id in _f62_degraded) or _f62_circuit.is_open(tenant_id)
    sla_under_2s = req.transfer_ms < 2000.0
    handoff_sha256 = hashlib.sha256(
        json.dumps(
            {
                'tenant_id': tenant_id,
                'thread_id': req.thread_id,
                'target_notebook_id': req.target_notebook_id,
                'presigned_manifest_count': req.presigned_manifest_count,
            },
            sort_keys=True,
            separators=(',', ':'),
        ).encode('utf-8')
    ).hexdigest()

    if degraded:
        _f62_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'thread_id': req.thread_id,
                'target_notebook_id': req.target_notebook_id,
                'presigned_manifest_count': req.presigned_manifest_count,
                'acl_preserved': True,
                'transfer_ms': req.transfer_ms,
                'sla_under_2s': sla_under_2s,
                'handoff_sha256': handoff_sha256,
                'mode': 'degraded_manifest_only_handoff',
            },
        }

    _f62_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'thread_id': req.thread_id,
            'target_notebook_id': req.target_notebook_id,
            'presigned_manifest_count': req.presigned_manifest_count,
            'acl_preserved': True,
            'transfer_ms': req.transfer_ms,
            'sla_under_2s': sla_under_2s,
            'handoff_sha256': handoff_sha256,
            'mode': 'r41_deep_notebook_bundle_transferred',
        },
    }
