"""R08-F38: Standalone Web Application session bootstrap & WCAG/independence enforcement."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from apps.web.standalone_web_app_schema import WebWorkspaceBootstrapRequest

FEATURE_ID = 'R08-F38'
EVENT_TYPE = 'com.kestrel.r08.standalone_web_application.v1'
REQUIRED_CORE_ROUTES = frozenset({'/chat', '/vault', '/models', '/tools', '/admin'})

_f38_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f38_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f38_degraded: set[str] = set()


class WebShellPolicyError(ValueError):
    """Raised when a standalone web workspace bootstrap violates WCAG AA or independence policy."""


def check_f38_rate_limit(tenant_id: str) -> bool:
    return _f38_rate_limiter.allow(tenant_id)


def evaluate_web_workspace_session(tenant_id: str, req: WebWorkspaceBootstrapRequest) -> dict[str, Any]:
    started = time.perf_counter()
    if req.enforce_wcag_aa and req.wcag_contrast_ratio < 4.5:
        raise WebShellPolicyError(f'WCAG AA contrast ratio enforcement requires >= 4.5, got {req.wcag_contrast_ratio}')
    if not req.standalone_independent:
        raise WebShellPolicyError('Standalone L1 independence guarantee cannot be disabled')

    degraded = bool(req.simulate_degraded) or (tenant_id in _f38_degraded) or _f38_circuit.is_open(tenant_id)

    normalized_routes = [route.strip() for route in req.enabled_routes]
    core_routes_complete = REQUIRED_CORE_ROUTES.issubset(set(normalized_routes))
    wcag_aa_compliant = req.wcag_contrast_ratio >= 4.5

    bootstrap_payload = {
        'tenant_id': tenant_id,
        'workspace_slug': req.workspace_slug,
        'enabled_routes': sorted(normalized_routes),
        'wcag_contrast_ratio': req.wcag_contrast_ratio,
        'enforce_wcag_aa': req.enforce_wcag_aa,
        'standalone_independent': True,
    }
    canonical = json.dumps(bootstrap_payload, sort_keys=True, separators=(',', ':')).encode('utf-8')
    session_bootstrap_sha256 = hashlib.sha256(canonical).hexdigest()

    if degraded:
        _f38_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'workspace_slug': req.workspace_slug,
                'enabled_routes': normalized_routes,
                'core_routes_complete': core_routes_complete,
                'wcag_aa_compliant': wcag_aa_compliant,
                'standalone_independent': True,
                'session_bootstrap_sha256': session_bootstrap_sha256,
                'mode': 'degraded_offline_shell_fallback',
            },
        }

    _f38_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'workspace_slug': req.workspace_slug,
            'enabled_routes': normalized_routes,
            'core_routes_complete': core_routes_complete,
            'wcag_aa_compliant': wcag_aa_compliant,
            'standalone_independent': True,
            'session_bootstrap_sha256': session_bootstrap_sha256,
            'mode': 'standalone_web_workspace_active',
        },
    }
