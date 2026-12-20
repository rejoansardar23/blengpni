"""R08-F41: Live R38 Routing, Cost & Latency HUD domain service."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from ux.hud.live_r38_routing_cost_latency_hud_schema import RoutingHudRequest

FEATURE_ID = 'R08-F41'
EVENT_TYPE = 'com.kestrel.r08.live_r38_routing_cost_latency_hud.v1'

_f41_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f41_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f41_degraded: set[str] = set()


def check_f41_rate_limit(tenant_id: str) -> bool:
    return _f41_rate_limiter.allow(tenant_id)


def evaluate_routing_hud(tenant_id: str, req: RoutingHudRequest) -> dict[str, Any]:
    started = time.perf_counter()
    degraded = bool(req.simulate_degraded) or (tenant_id in _f41_degraded) or _f41_circuit.is_open(tenant_id)

    estimated_cost_usd = round(
        (req.prompt_tokens / 1000.0) * req.prompt_cost_per_1k
        + (req.completion_tokens / 1000.0) * req.completion_cost_per_1k,
        6,
    )
    total_tokens = req.prompt_tokens + req.completion_tokens
    sla_within_20ms_hud = req.hud_render_ms < 20.0
    hud_snapshot_sha256 = hashlib.sha256(
        json.dumps(
            {
                'tenant_id': tenant_id,
                'model_id': req.model_id,
                'route_tier': req.route_tier,
                'total_tokens': total_tokens,
                'estimated_cost_usd': estimated_cost_usd,
                'prompt_sha256': req.prompt_sha256,
            },
            sort_keys=True,
            separators=(',', ':'),
        ).encode('utf-8')
    ).hexdigest()

    if degraded:
        _f41_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'model_id': req.model_id,
                'route_tier': req.route_tier,
                'total_tokens': total_tokens,
                'estimated_cost_usd': estimated_cost_usd,
                'zero_prompt_leak': True,
                'sla_within_20ms_hud': sla_within_20ms_hud,
                'hud_snapshot_sha256': hud_snapshot_sha256,
                'mode': 'degraded_collapsible_pill_only',
            },
        }

    _f41_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'model_id': req.model_id,
            'route_tier': req.route_tier,
            'total_tokens': total_tokens,
            'estimated_cost_usd': estimated_cost_usd,
            'zero_prompt_leak': True,
            'sla_within_20ms_hud': sla_within_20ms_hud,
            'hud_snapshot_sha256': hud_snapshot_sha256,
            'mode': 'live_r38_hud_streaming',
        },
    }
