"""R08-F77: Custom Enterprise Branded Assistants (GPTs v2) domain service."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from assistants.custom.enterprise_branded_assistants_schema import CustomAssistantRequest

FEATURE_ID = 'R08-F77'
EVENT_TYPE = 'com.kestrel.r08.custom_enterprise_branded_assistants_gpts_v2.v1'

_f77_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f77_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f77_degraded: set[str] = set()


class DlpAndCitationRequiredError(PermissionError):
    """Raised when a custom enterprise assistant lacks mandatory DLP or citation controls."""


def check_f77_rate_limit(tenant_id: str) -> bool:
    return _f77_rate_limiter.allow(tenant_id)


def evaluate_custom_assistant(tenant_id: str, req: CustomAssistantRequest) -> dict[str, Any]:
    started = time.perf_counter()
    if not (req.dlp_enabled and req.citation_mandatory):
        raise DlpAndCitationRequiredError(
            'Custom enterprise assistants require both dlp_enabled=True and citation_mandatory=True'
        )

    degraded = bool(req.simulate_degraded) or (tenant_id in _f77_degraded) or _f77_circuit.is_open(tenant_id)
    sla_under_3min_creation = req.creation_time_sec < 180.0
    assistant_manifest_sha256 = hashlib.sha256(
        json.dumps(
            {
                'tenant_id': tenant_id,
                'assistant_slug': req.assistant_slug,
                'creation_time_sec': req.creation_time_sec,
                'dlp_enabled': req.dlp_enabled,
                'citation_mandatory': req.citation_mandatory,
                'owner_expiry_days': req.owner_expiry_days,
            },
            sort_keys=True,
            separators=(',', ':'),
        ).encode('utf-8')
    ).hexdigest()

    if degraded:
        _f77_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'assistant_slug': req.assistant_slug,
                'creation_time_sec': req.creation_time_sec,
                'sla_under_3min_creation': sla_under_3min_creation,
                'dlp_enabled': True,
                'citation_mandatory': True,
                'owner_expiry_days': req.owner_expiry_days,
                'assistant_manifest_sha256': assistant_manifest_sha256,
                'mode': 'degraded_catalog_cache_fallback',
            },
        }

    _f77_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'assistant_slug': req.assistant_slug,
            'creation_time_sec': req.creation_time_sec,
            'sla_under_3min_creation': sla_under_3min_creation,
            'dlp_enabled': True,
            'citation_mandatory': True,
            'owner_expiry_days': req.owner_expiry_days,
            'assistant_manifest_sha256': assistant_manifest_sha256,
            'mode': 'enterprise_assistant_published',
        },
    }
