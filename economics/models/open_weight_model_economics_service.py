"""R08-F79: Open-Weight AI Model Research & Unit Economics domain service."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from economics.models.open_weight_model_economics_schema import ModelEconomicsRequest

FEATURE_ID = 'R08-F79'
EVENT_TYPE = 'com.kestrel.r08.open_weight_ai_model_research_unit_economics.v1'

_f79_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f79_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f79_degraded: set[str] = set()


class E2eeFlywheelExclusionRequiredError(PermissionError):
    """Raised when unit economics evaluation does not exclude E2EE rooms from flywheel training."""


def check_f79_rate_limit(tenant_id: str) -> bool:
    return _f79_rate_limiter.allow(tenant_id)


def evaluate_model_economics(tenant_id: str, req: ModelEconomicsRequest) -> dict[str, Any]:
    started = time.perf_counter()
    if not req.e2ee_rooms_excluded:
        raise E2eeFlywheelExclusionRequiredError('Open-weight model economics requires e2ee_rooms_excluded=True')

    degraded = bool(req.simulate_degraded) or (tenant_id in _f79_degraded) or _f79_circuit.is_open(tenant_id)
    seat_inference_cost_usd = round(req.monthly_tokens_per_seat_millions * req.cost_per_1m_tokens_usd, 4)
    gross_margin_pct = round(
        max(0.0, ((req.seat_price_usd - seat_inference_cost_usd) / req.seat_price_usd) * 100.0),
        2,
    )
    meets_90pct_margin_target = gross_margin_pct >= 90.0
    economics_sha256 = hashlib.sha256(
        json.dumps(
            {
                'tenant_id': tenant_id,
                'tier_profile': req.tier_profile,
                'monthly_tokens_per_seat_millions': req.monthly_tokens_per_seat_millions,
                'cost_per_1m_tokens_usd': req.cost_per_1m_tokens_usd,
                'seat_inference_cost_usd': seat_inference_cost_usd,
                'seat_price_usd': req.seat_price_usd,
                'gross_margin_pct': gross_margin_pct,
                'e2ee_rooms_excluded': True,
            },
            sort_keys=True,
            separators=(',', ':'),
        ).encode('utf-8')
    ).hexdigest()

    if degraded:
        _f79_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'tier_profile': req.tier_profile,
                'cost_per_1m_tokens_usd': req.cost_per_1m_tokens_usd,
                'seat_inference_cost_usd': seat_inference_cost_usd,
                'seat_price_usd': req.seat_price_usd,
                'gross_margin_pct': gross_margin_pct,
                'meets_90pct_margin_target': meets_90pct_margin_target,
                'e2ee_rooms_excluded': True,
                'economics_sha256': economics_sha256,
                'mode': 'degraded_static_ratecard_fallback',
            },
        }

    _f79_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'tier_profile': req.tier_profile,
            'cost_per_1m_tokens_usd': req.cost_per_1m_tokens_usd,
            'seat_inference_cost_usd': seat_inference_cost_usd,
            'seat_price_usd': req.seat_price_usd,
            'gross_margin_pct': gross_margin_pct,
            'meets_90pct_margin_target': meets_90pct_margin_target,
            'e2ee_rooms_excluded': True,
            'economics_sha256': economics_sha256,
            'mode': 'live_open_weight_unit_economics_evaluated',
        },
    }
