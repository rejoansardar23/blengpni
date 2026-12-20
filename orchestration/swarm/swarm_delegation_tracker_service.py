"""R08-F72: R11 Swarm Delegation & Inline PR/Issue Tracker domain service."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from orchestration.swarm.swarm_delegation_tracker_schema import SwarmTrackerRequest

FEATURE_ID = 'R08-F72'
EVENT_TYPE = 'com.kestrel.r08.r11_swarm_delegation_inline_pr_issue_tracker.v1'

_f72_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f72_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f72_degraded: set[str] = set()


class RepoAclInheritanceRequiredError(PermissionError):
    """Raised when R11 swarm delegation does not inherit repository ACLs."""


class IncompleteStepVisibilityError(ValueError):
    """Raised when visible_steps != total_steps (violating 100% live step visibility)."""


def check_f72_rate_limit(tenant_id: str) -> bool:
    return _f72_rate_limiter.allow(tenant_id)


def evaluate_swarm_tracker(tenant_id: str, req: SwarmTrackerRequest) -> dict[str, Any]:
    started = time.perf_counter()
    if not req.repo_acl_inherited:
        raise RepoAclInheritanceRequiredError('R11 swarm delegation requires repo_acl_inherited=True')
    if req.visible_steps != req.total_steps:
        raise IncompleteStepVisibilityError(
            f'visible_steps ({req.visible_steps}) must equal total_steps ({req.total_steps}) for 100% visibility'
        )

    degraded = bool(req.simulate_degraded) or (tenant_id in _f72_degraded) or _f72_circuit.is_open(tenant_id)
    swarm_run_sha256 = hashlib.sha256(
        json.dumps(
            {
                'tenant_id': tenant_id,
                'repo_slug': req.repo_slug,
                'total_steps': req.total_steps,
                'visible_steps': req.visible_steps,
            },
            sort_keys=True,
            separators=(',', ':'),
        ).encode('utf-8')
    ).hexdigest()

    if degraded:
        _f72_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'repo_slug': req.repo_slug,
                'total_steps': req.total_steps,
                'visible_steps': req.visible_steps,
                'visibility_pct': 100.0,
                'repo_acl_inherited': True,
                'swarm_run_sha256': swarm_run_sha256,
                'mode': 'degraded_collapsed_milestone_poll',
            },
        }

    _f72_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'repo_slug': req.repo_slug,
            'total_steps': req.total_steps,
            'visible_steps': req.visible_steps,
            'visibility_pct': 100.0,
            'repo_acl_inherited': True,
            'swarm_run_sha256': swarm_run_sha256,
            'mode': 'r11_live_swarm_cockpit_active',
        },
    }
