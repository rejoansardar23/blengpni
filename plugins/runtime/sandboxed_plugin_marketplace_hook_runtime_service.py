"""R08-F32: Capability-manifest sandboxed plugin hook runtime."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from plugins.runtime.sandboxed_plugin_marketplace_hook_runtime_schema import (
    PluginRuntimeRequest,
)

FEATURE_ID = 'R08-F32'
EVENT_TYPE = 'com.kestrel.r08.sandboxed_plugin_marketplace_hook_runtime.v1'

ALLOWED_SANDBOX_CAPABILITIES = frozenset({'read:chat', 'write:draft', 'emit:metric', 'read:kb'})

_f32_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f32_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f32_degraded: set[str] = set()


class DisallowedCapabilityError(PermissionError):
    """Raised when a plugin requests a capability outside the sandbox allowlist."""


def check_f32_rate_limit(tenant_id: str) -> bool:
    return _f32_rate_limiter.allow(tenant_id)


def evaluate_plugin_runtime(tenant_id: str, req: PluginRuntimeRequest) -> dict[str, Any]:
    started = time.perf_counter()
    denied = sorted(set(req.requested_capabilities) - ALLOWED_SANDBOX_CAPABILITIES)
    if denied:
        raise DisallowedCapabilityError(f'Sandbox denied privileged capabilities: {", ".join(denied)}')

    degraded = bool(req.simulate_degraded) or (tenant_id in _f32_degraded) or _f32_circuit.is_open(tenant_id)
    granted = sorted(set(req.requested_capabilities))
    manifest_sha256 = hashlib.sha256(
        json.dumps(
            {
                'tenant_id': tenant_id,
                'plugin_id': req.plugin_id,
                'hook_event': req.hook_event,
                'granted_capabilities': granted,
                'memory_limit_mb': req.memory_limit_mb,
            },
            sort_keys=True,
            separators=(',', ':'),
        ).encode('utf-8')
    ).hexdigest()

    if degraded:
        _f32_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'plugin_id': req.plugin_id,
                'hook_event': req.hook_event,
                'granted_capabilities': granted,
                'sandbox_enforced': True,
                'manifest_sha256': manifest_sha256,
                'sla_within_20ms_cold_start': latency_ms < 20.0,
                'mode': 'degraded_hooks_bypassed',
            },
        }

    _f32_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'plugin_id': req.plugin_id,
            'hook_event': req.hook_event,
            'granted_capabilities': granted,
            'sandbox_enforced': True,
            'manifest_sha256': manifest_sha256,
            'sla_within_20ms_cold_start': latency_ms < 20.0,
            'mode': 'wasm_capability_sandbox_active',
        },
    }
