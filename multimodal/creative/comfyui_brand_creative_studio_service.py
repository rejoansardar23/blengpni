"""R08-F64: Inline R17 ComfyUI Brand-Safe Creative Studio domain service."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from multimodal.creative.comfyui_brand_creative_studio_schema import CreativeStudioRequest

FEATURE_ID = 'R08-F64'
EVENT_TYPE = 'com.kestrel.r08.inline_r17_comfyui_brand_safe_creative_studio.v1'

_f64_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f64_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f64_degraded: set[str] = set()


class C2paWatermarkRequiredError(ValueError):
    """Raised when a creative studio render request disables mandatory C2PA watermarking."""


def check_f64_rate_limit(tenant_id: str) -> bool:
    return _f64_rate_limiter.allow(tenant_id)


def evaluate_creative_studio(tenant_id: str, req: CreativeStudioRequest) -> dict[str, Any]:
    started = time.perf_counter()
    if not req.c2pa_watermark:
        raise C2paWatermarkRequiredError('Brand-safe creative studio jobs require c2pa_watermark=True')

    degraded = bool(req.simulate_degraded) or (tenant_id in _f64_degraded) or _f64_circuit.is_open(tenant_id)
    sla_under_8s_preview = req.preview_latency_ms < 8000.0
    c2pa_manifest_sha256 = hashlib.sha256(
        json.dumps(
            {
                'tenant_id': tenant_id,
                'prompt': req.prompt,
                'brand_lora_id': req.brand_lora_id,
                'c2pa_watermark': req.c2pa_watermark,
                'layer_count': req.layer_count,
            },
            sort_keys=True,
            separators=(',', ':'),
        ).encode('utf-8')
    ).hexdigest()

    if degraded:
        _f64_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'brand_lora_id': req.brand_lora_id,
                'c2pa_watermark': req.c2pa_watermark,
                'layer_count': req.layer_count,
                'preview_latency_ms': req.preview_latency_ms,
                'sla_under_8s_preview': sla_under_8s_preview,
                'c2pa_manifest_sha256': c2pa_manifest_sha256,
                'mode': 'degraded_queued_preview',
            },
        }

    _f64_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'brand_lora_id': req.brand_lora_id,
            'c2pa_watermark': req.c2pa_watermark,
            'layer_count': req.layer_count,
            'preview_latency_ms': req.preview_latency_ms,
            'sla_under_8s_preview': sla_under_8s_preview,
            'c2pa_manifest_sha256': c2pa_manifest_sha256,
            'mode': 'comfyui_brand_safe_active',
        },
    }
