"""R08-F53: Immutable WORM Compliance Archive & eDiscovery UI gating, signing & fallback."""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)
from open_webui.utils.blengpni_auth_guard import get_validated_signing_secret

from enterprise.compliance.worm_compliance_ediscovery_schema import WormArchiveRequest

FEATURE_ID = 'R08-F53'
EVENT_TYPE = 'com.kestrel.r08.immutable_worm_compliance_archive_ediscovery_ui.v1'

_f53_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f53_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f53_degraded: set[str] = set()


class LegalHoldRetentionError(ValueError):
    """Raised when an active legal hold specifies fewer than 365 retention days."""


def check_f53_rate_limit(tenant_id: str) -> bool:
    return _f53_rate_limiter.allow(tenant_id)


def evaluate_worm_archive(tenant_id: str, req: WormArchiveRequest) -> dict[str, Any]:
    started = time.perf_counter()
    if req.legal_hold_active and req.retention_days < 365:
        raise LegalHoldRetentionError(
            f'Case {req.case_id} has an active legal hold and requires at least 365 retention days '
            f'(got {req.retention_days})'
        )

    degraded = bool(req.simulate_degraded) or (tenant_id in _f53_degraded) or _f53_circuit.is_open(tenant_id)
    custodian_count = len(req.custodian_emails)
    sla_within_2s_export = req.export_latency_ms < 2000.0

    bundle_payload = {
        'tenant_id': tenant_id,
        'feature_id': FEATURE_ID,
        'case_id': req.case_id,
        'custodian_emails': sorted(req.custodian_emails),
        'custodian_count': custodian_count,
        'legal_hold_active': req.legal_hold_active,
        'retention_days': req.retention_days,
        'sla_within_2s_export': sla_within_2s_export,
    }
    canonical = json.dumps(bundle_payload, sort_keys=True, separators=(',', ':')).encode('utf-8')
    worm_hmac = hmac.new(get_validated_signing_secret(), canonical, hashlib.sha256).hexdigest()

    if degraded:
        _f53_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'case_id': req.case_id,
                'custodian_count': custodian_count,
                'legal_hold_active': req.legal_hold_active,
                'retention_days': req.retention_days,
                'sla_within_2s_export': sla_within_2s_export,
                'worm_hmac_sha256': worm_hmac,
                'sla_within_500ms_degraded_fallback': latency_ms < 500.0,
                'mode': 'degraded_cold_tier_fallback',
            },
        }

    _f53_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'case_id': req.case_id,
            'custodian_count': custodian_count,
            'legal_hold_active': req.legal_hold_active,
            'retention_days': req.retention_days,
            'sla_within_2s_export': sla_within_2s_export,
            'worm_hmac_sha256': worm_hmac,
            'sla_within_500ms_degraded_fallback': latency_ms < 500.0,
            'mode': 'immutable_worm_archive_sealed',
        },
    }
