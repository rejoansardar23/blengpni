"""R08-F78: Proactive Context-Aware Workspace Digest Rail domain service."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from workspace.digest.proactive_workspace_digest_schema import DigestRailRequest

FEATURE_ID = 'R08-F78'
EVENT_TYPE = 'com.kestrel.r08.proactive_context_aware_workspace_digest_rail.v1'

_f78_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f78_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f78_degraded: set[str] = set()


class UserAclFeedRequiredError(PermissionError):
    """Raised when workspace digest rail feed is not restricted to user ACLs."""


def check_f78_rate_limit(tenant_id: str) -> bool:
    return _f78_rate_limiter.allow(tenant_id)


def evaluate_digest_rail(tenant_id: str, req: DigestRailRequest) -> dict[str, Any]:
    started = time.perf_counter()
    if not req.user_acl_only:
        raise UserAclFeedRequiredError('Workspace digest rail requires user_acl_only=True')

    degraded = bool(req.simulate_degraded) or (tenant_id in _f78_degraded) or _f78_circuit.is_open(tenant_id)
    kpi_over_35pct_clicks = req.daily_click_rate_pct > 35.0
    digest_feed_sha256 = hashlib.sha256(
        json.dumps(
            {
                'tenant_id': tenant_id,
                'workspace_slug': req.workspace_slug,
                'daily_click_rate_pct': req.daily_click_rate_pct,
                'user_acl_only': req.user_acl_only,
                'adaptive_mute_enabled': req.adaptive_mute_enabled,
            },
            sort_keys=True,
            separators=(',', ':'),
        ).encode('utf-8')
    ).hexdigest()

    if degraded:
        _f78_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'workspace_slug': req.workspace_slug,
                'daily_click_rate_pct': req.daily_click_rate_pct,
                'kpi_over_35pct_clicks': kpi_over_35pct_clicks,
                'user_acl_only': True,
                'adaptive_mute_enabled': req.adaptive_mute_enabled,
                'digest_feed_sha256': digest_feed_sha256,
                'mode': 'degraded_static_digest_fallback',
            },
        }

    _f78_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'workspace_slug': req.workspace_slug,
            'daily_click_rate_pct': req.daily_click_rate_pct,
            'kpi_over_35pct_clicks': kpi_over_35pct_clicks,
            'user_acl_only': True,
            'adaptive_mute_enabled': req.adaptive_mute_enabled,
            'digest_feed_sha256': digest_feed_sha256,
            'mode': 'proactive_context_aware_digest_active',
        },
    }
