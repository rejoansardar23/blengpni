"""R08-F47: Zero-egress CSP sandbox generator for Interactive Artifact Canvas v2."""

from __future__ import annotations

import hashlib
import json
import secrets
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from ux.canvas_v2.sandboxed_interactive_artifact_canvas_v2_schema import ArtifactCanvasRequest

FEATURE_ID = 'R08-F47'
EVENT_TYPE = 'com.kestrel.r08.sandboxed_interactive_artifact_canvas_v2.v1'

_f47_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f47_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f47_degraded: set[str] = set()


class UnsafeSandboxCspError(ValueError):
    """Raised when sandbox flags or connect-src violate strict origin/zero-egress isolation."""


def check_f47_rate_limit(tenant_id: str) -> bool:
    return _f47_rate_limiter.allow(tenant_id)


def evaluate_artifact_canvas(tenant_id: str, req: ArtifactCanvasRequest) -> dict[str, Any]:
    started = time.perf_counter()
    flag_set = {f.strip().lower() for f in req.sandbox_flags}
    if 'allow-scripts' in flag_set and 'allow-same-origin' in flag_set:
        raise UnsafeSandboxCspError('Combining allow-scripts with allow-same-origin breaks iframe origin isolation')
    if 'unsafe-eval' in flag_set:
        raise UnsafeSandboxCspError('unsafe-eval is forbidden in zero-egress artifact sandboxes')
    if req.zero_egress and req.connect_src_hosts:
        raise UnsafeSandboxCspError('External connect-src hosts are forbidden when zero_egress=True')

    degraded = bool(req.simulate_degraded) or (tenant_id in _f47_degraded) or _f47_circuit.is_open(tenant_id)
    nonce = secrets.token_hex(12)
    connect_src = "'none'" if req.zero_egress else ' '.join(sorted(set(req.connect_src_hosts)))
    csp_header = (
        f"default-src 'none'; script-src 'nonce-{nonce}'; style-src 'unsafe-inline'; "
        f"connect-src {connect_src}; base-uri 'none'; form-action 'none'"
    )
    sla_within_400ms_boot = req.preview_boot_ms < 400.0
    sandbox_manifest_sha256 = hashlib.sha256(
        json.dumps(
            {
                'tenant_id': tenant_id,
                'artifact_title': req.artifact_title,
                'sandbox_flags': sorted(flag_set),
                'zero_egress': req.zero_egress,
            },
            sort_keys=True,
            separators=(',', ':'),
        ).encode('utf-8')
    ).hexdigest()

    if degraded:
        _f47_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'artifact_title': req.artifact_title,
                'csp_header': csp_header,
                'zero_egress': req.zero_egress,
                'sla_within_400ms_boot': sla_within_400ms_boot,
                'sandbox_manifest_sha256': sandbox_manifest_sha256,
                'mode': 'degraded_static_code_preview',
            },
        }

    _f47_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'artifact_title': req.artifact_title,
            'csp_header': csp_header,
            'zero_egress': req.zero_egress,
            'sla_within_400ms_boot': sla_within_400ms_boot,
            'sandbox_manifest_sha256': sandbox_manifest_sha256,
            'mode': 'sandboxed_iframe_live_active',
        },
    }
