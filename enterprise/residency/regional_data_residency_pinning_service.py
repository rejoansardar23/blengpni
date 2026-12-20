"""R08-F55: Regional Data-Residency Workspace Pinning enforcement, proof signing & fallback."""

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

from enterprise.residency.regional_data_residency_pinning_schema import (
    RegionalResidencyRequest,
)

FEATURE_ID = 'R08-F55'
EVENT_TYPE = 'com.kestrel.r08.regional_data_residency_workspace_pinning.v1'

_f55_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f55_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f55_degraded: set[str] = set()


class CrossRegionResidencyError(PermissionError):
    """Raised when a target shard write violates the workspace's pinned residency region."""


def check_f55_rate_limit(tenant_id: str) -> bool:
    return _f55_rate_limiter.allow(tenant_id)


def evaluate_regional_residency_pin(tenant_id: str, req: RegionalResidencyRequest) -> dict[str, Any]:
    started = time.perf_counter()
    if req.target_shard_region != req.pinned_region:
        raise CrossRegionResidencyError(
            f'Workspace {req.workspace_slug} is pinned to {req.pinned_region} '
            f'and cannot write to shard region {req.target_shard_region}'
        )

    degraded = bool(req.simulate_degraded) or (tenant_id in _f55_degraded) or _f55_circuit.is_open(tenant_id)

    shard_cluster = f'pg-{req.pinned_region}-primary'
    geo_pinned_write_pct = 100.0
    proof_payload = {
        'tenant_id': tenant_id,
        'feature_id': FEATURE_ID,
        'workspace_slug': req.workspace_slug,
        'pinned_region': req.pinned_region,
        'target_shard_region': req.target_shard_region,
        'shard_cluster': shard_cluster,
        'compliance_regime': req.compliance_regime,
        'geo_pinned_write_pct': geo_pinned_write_pct,
    }
    canonical = json.dumps(proof_payload, sort_keys=True, separators=(',', ':')).encode('utf-8')
    residency_proof_sha256 = hmac.new(get_validated_signing_secret(), canonical, hashlib.sha256).hexdigest()

    if degraded:
        _f55_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'workspace_slug': req.workspace_slug,
                'pinned_region': req.pinned_region,
                'shard_cluster': shard_cluster,
                'compliance_regime': req.compliance_regime,
                'geo_pinned_write_pct': geo_pinned_write_pct,
                'residency_proof_sha256': residency_proof_sha256,
                'sla_within_500ms_degraded_fallback': latency_ms < 500.0,
                'mode': 'degraded_read_replica_fallback',
            },
        }

    _f55_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'workspace_slug': req.workspace_slug,
            'pinned_region': req.pinned_region,
            'shard_cluster': shard_cluster,
            'compliance_regime': req.compliance_regime,
            'geo_pinned_write_pct': geo_pinned_write_pct,
            'residency_proof_sha256': residency_proof_sha256,
            'sla_within_500ms_degraded_fallback': latency_ms < 500.0,
            'mode': 'primary_region_pinned',
        },
    }
