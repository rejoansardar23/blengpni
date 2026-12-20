"""R08-F73: R15 OpenMausBot Live Browser-Pane Co-Pilot domain service."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from actuation.browser.openmausbot_browser_copilot_schema import BrowserCopilotRequest

FEATURE_ID = 'R08-F73'
EVENT_TYPE = 'com.kestrel.r08.r15_openmausbot_live_browser_pane_co_pilot.v1'

_f73_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f73_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f73_degraded: set[str] = set()


class ZeroPlaintext2faRequiredError(PermissionError):
    """Raised when a browser co-pilot session attempts to bypass zero-plaintext 2FA enforcement."""


def check_f73_rate_limit(tenant_id: str) -> bool:
    return _f73_rate_limiter.allow(tenant_id)


def evaluate_browser_copilot(tenant_id: str, req: BrowserCopilotRequest) -> dict[str, Any]:
    started = time.perf_counter()
    if not req.zero_plaintext_2fa:
        raise ZeroPlaintext2faRequiredError(
            'zero_plaintext_2fa must remain True for OpenMausBot live browser-pane co-pilot sessions'
        )

    degraded = bool(req.simulate_degraded) or (tenant_id in _f73_degraded) or _f73_circuit.is_open(tenant_id)
    sla_under_150ms_takeover = req.takeover_rtt_ms < 150.0
    browser_session_sha256 = hashlib.sha256(
        json.dumps(
            {
                'tenant_id': tenant_id,
                'portal_domain': req.portal_domain,
                'takeover_rtt_ms': req.takeover_rtt_ms,
                'zero_plaintext_2fa': req.zero_plaintext_2fa,
                'durable_resume_enabled': req.durable_resume_enabled,
            },
            sort_keys=True,
            separators=(',', ':'),
        ).encode('utf-8')
    ).hexdigest()

    if degraded:
        _f73_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'portal_domain': req.portal_domain,
                'takeover_rtt_ms': req.takeover_rtt_ms,
                'sla_under_150ms_takeover': sla_under_150ms_takeover,
                'zero_plaintext_2fa': req.zero_plaintext_2fa,
                'durable_resume_enabled': req.durable_resume_enabled,
                'browser_session_sha256': browser_session_sha256,
                'mode': 'degraded_durable_object_resume_fallback',
            },
        }

    _f73_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'portal_domain': req.portal_domain,
            'takeover_rtt_ms': req.takeover_rtt_ms,
            'sla_under_150ms_takeover': sla_under_150ms_takeover,
            'zero_plaintext_2fa': req.zero_plaintext_2fa,
            'durable_resume_enabled': req.durable_resume_enabled,
            'browser_session_sha256': browser_session_sha256,
            'mode': 'live_browser_pane_copilot_verified',
        },
    }
