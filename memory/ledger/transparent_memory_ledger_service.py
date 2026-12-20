"""R08-F56: Transparent Personal & Team Memory Ledger UI domain service."""

from __future__ import annotations

import hashlib
import json
import math
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from memory.ledger.transparent_memory_ledger_schema import MemoryLedgerRequest

FEATURE_ID = 'R08-F56'
EVENT_TYPE = 'com.kestrel.r08.transparent_personal_team_memory_ledger_ui.v1'

_f56_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f56_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f56_degraded: set[str] = set()


class TeamMemoryApprovalError(PermissionError):
    """Raised when a team-scoped memory write lacks owner approval."""


def check_f56_rate_limit(tenant_id: str) -> bool:
    return _f56_rate_limiter.allow(tenant_id)


def evaluate_memory_ledger(tenant_id: str, req: MemoryLedgerRequest) -> dict[str, Any]:
    started = time.perf_counter()
    if req.scope == 'team' and not req.owner_role_approved:
        raise TeamMemoryApprovalError('Team-scoped memory entries require explicit owner_role_approved=True')

    degraded = bool(req.simulate_degraded) or (tenant_id in _f56_degraded) or _f56_circuit.is_open(tenant_id)
    decayed_confidence = round(req.base_confidence * math.exp(-0.02 * req.age_days), 4)
    stale_flagged = decayed_confidence < 0.5
    ledger_sha256 = hashlib.sha256(
        json.dumps(
            {
                'tenant_id': tenant_id,
                'scope': req.scope,
                'memory_key': req.memory_key,
                'memory_value': req.memory_value,
                'ttl_days': req.ttl_days,
            },
            sort_keys=True,
            separators=(',', ':'),
        ).encode('utf-8')
    ).hexdigest()

    if degraded:
        _f56_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'scope': req.scope,
                'memory_key': req.memory_key,
                'decayed_confidence': decayed_confidence,
                'stale_flagged': stale_flagged,
                'ttl_days': req.ttl_days,
                'ledger_sha256': ledger_sha256,
                'mode': 'degraded_readonly_memory_cache',
            },
        }

    _f56_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'scope': req.scope,
            'memory_key': req.memory_key,
            'decayed_confidence': decayed_confidence,
            'stale_flagged': stale_flagged,
            'ttl_days': req.ttl_days,
            'ledger_sha256': ledger_sha256,
            'mode': 'transparent_ledger_active',
        },
    }
