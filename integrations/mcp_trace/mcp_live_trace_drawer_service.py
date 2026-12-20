"""R08-F46: MCP Live Trace Drawer with recursive secret scrubbing & 1MB truncation guard."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from integrations.mcp_trace.mcp_live_trace_drawer_schema import McpTraceReplayRequest

FEATURE_ID = 'R08-F46'
EVENT_TYPE = 'com.kestrel.r08.mcp_live_trace_drawer_payload_replay.v1'
MAX_PAYLOAD_BYTES = 1_048_576
_SECRET_KEYWORDS = ('authorization', 'api_key', 'apikey', 'password', 'token', 'secret', 'cookie')

_f46_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f46_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f46_degraded: set[str] = set()


def check_f46_rate_limit(tenant_id: str) -> bool:
    return _f46_rate_limiter.allow(tenant_id)


def scrub_secrets(obj: Any) -> Any:
    if isinstance(obj, dict):
        cleaned: dict[str, Any] = {}
        for k, v in obj.items():
            key_lower = str(k).lower()
            if any(sec in key_lower for sec in _SECRET_KEYWORDS):
                cleaned[str(k)] = '[REDACTED_SECRET]'
            else:
                cleaned[str(k)] = scrub_secrets(v)
        return cleaned
    if isinstance(obj, list):
        return [scrub_secrets(item) for item in obj]
    return obj


def evaluate_mcp_trace(tenant_id: str, req: McpTraceReplayRequest) -> dict[str, Any]:
    started = time.perf_counter()
    degraded = bool(req.simulate_degraded) or (tenant_id in _f46_degraded) or _f46_circuit.is_open(tenant_id)

    scrubbed = scrub_secrets(req.request_payload)
    truncated = req.payload_bytes > MAX_PAYLOAD_BYTES
    effective_bytes = min(req.payload_bytes, MAX_PAYLOAD_BYTES)
    trace_replay_sha256 = hashlib.sha256(
        json.dumps(
            {
                'tenant_id': tenant_id,
                'traceparent': req.traceparent,
                'tool_name': req.tool_name,
                'scrubbed_payload': scrubbed,
                'truncated': truncated,
            },
            sort_keys=True,
            separators=(',', ':'),
        ).encode('utf-8')
    ).hexdigest()

    if degraded:
        _f46_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'traceparent': req.traceparent,
                'tool_name': req.tool_name,
                'scrubbed_payload': scrubbed,
                'truncated': truncated,
                'effective_bytes': effective_bytes,
                'trace_replay_sha256': trace_replay_sha256,
                'mode': 'degraded_metadata_only_trace',
            },
        }

    _f46_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'traceparent': req.traceparent,
            'tool_name': req.tool_name,
            'scrubbed_payload': scrubbed,
            'truncated': truncated,
            'effective_bytes': effective_bytes,
            'trace_replay_sha256': trace_replay_sha256,
            'mode': 'live_trace_replay_ready',
        },
    }
