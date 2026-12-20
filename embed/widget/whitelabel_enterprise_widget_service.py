"""R08-F74: Embeddable White-Label Enterprise AI Widget domain service."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from embed.widget.whitelabel_enterprise_widget_schema import WhitelabelWidgetRequest

FEATURE_ID = 'R08-F74'
EVENT_TYPE = 'com.kestrel.r08.embeddable_white_label_enterprise_ai_widget.v1'

_f74_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f74_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f74_degraded: set[str] = set()


class StrictCspCorsRequiredError(PermissionError):
    """Raised when strict CSP frame-ancestors/CORS enforcement is disabled for a widget."""


class WidgetBundleOverLimitError(ValueError):
    """Raised when the widget bundle size meets or exceeds the 80.0 KB SLA ceiling."""


def check_f74_rate_limit(tenant_id: str) -> bool:
    return _f74_rate_limiter.allow(tenant_id)


def evaluate_whitelabel_widget(tenant_id: str, req: WhitelabelWidgetRequest) -> dict[str, Any]:
    started = time.perf_counter()
    if not req.csp_frame_ancestors_strict:
        raise StrictCspCorsRequiredError('csp_frame_ancestors_strict must be True to enforce strict CSP/CORS isolation')
    if req.bundle_size_kb >= 80.0:
        raise WidgetBundleOverLimitError(f'bundle_size_kb ({req.bundle_size_kb}) must be strictly under 80.0 KB')

    degraded = bool(req.simulate_degraded) or (tenant_id in _f74_degraded) or _f74_circuit.is_open(tenant_id)
    sla_under_80kb_bundle = req.bundle_size_kb < 80.0
    widget_bundle_sha256 = hashlib.sha256(
        json.dumps(
            {
                'tenant_id': tenant_id,
                'host_origin': req.host_origin,
                'bundle_size_kb': req.bundle_size_kb,
                'shadow_dom_isolated': req.shadow_dom_isolated,
                'csp_frame_ancestors_strict': req.csp_frame_ancestors_strict,
                'oidc_passthrough': req.oidc_passthrough,
            },
            sort_keys=True,
            separators=(',', ':'),
        ).encode('utf-8')
    ).hexdigest()

    if degraded:
        _f74_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'host_origin': req.host_origin,
                'bundle_size_kb': req.bundle_size_kb,
                'sla_under_80kb_bundle': sla_under_80kb_bundle,
                'shadow_dom_isolated': req.shadow_dom_isolated,
                'csp_frame_ancestors_strict': req.csp_frame_ancestors_strict,
                'oidc_passthrough': req.oidc_passthrough,
                'widget_bundle_sha256': widget_bundle_sha256,
                'mode': 'degraded_static_embed_fallback',
            },
        }

    _f74_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'host_origin': req.host_origin,
            'bundle_size_kb': req.bundle_size_kb,
            'sla_under_80kb_bundle': sla_under_80kb_bundle,
            'shadow_dom_isolated': req.shadow_dom_isolated,
            'csp_frame_ancestors_strict': req.csp_frame_ancestors_strict,
            'oidc_passthrough': req.oidc_passthrough,
            'widget_bundle_sha256': widget_bundle_sha256,
            'mode': 'shadow_dom_widget_verified',
        },
    }
