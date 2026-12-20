"""R08-F50: One-Click Artifact-to-R36/R01/R05 Promotion gating, manifest signing & fallback."""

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

from integrations.promotion.artifact_promotion_schema import ArtifactPromotionRequest

FEATURE_ID = 'R08-F50'
EVENT_TYPE = 'com.kestrel.r08.one_click_artifact_to_r36_r01_r05_promotion.v1'

_f50_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f50_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f50_degraded: set[str] = set()


class ExportScopeDeniedError(PermissionError):
    """Raised when an artifact promotion is attempted without R22 export scope approval."""


def check_f50_rate_limit(tenant_id: str) -> bool:
    return _f50_rate_limiter.allow(tenant_id)


def evaluate_artifact_promotion(tenant_id: str, req: ArtifactPromotionRequest) -> dict[str, Any]:
    started = time.perf_counter()
    if not req.r22_export_scope_granted:
        raise ExportScopeDeniedError(
            f'Artifact {req.artifact_id} cannot be promoted to {req.target_repo} without R22 export scope'
        )

    degraded = bool(req.simulate_degraded) or (tenant_id in _f50_degraded) or _f50_circuit.is_open(tenant_id)

    manifest_payload = {
        'tenant_id': tenant_id,
        'feature_id': FEATURE_ID,
        'artifact_id': req.artifact_id,
        'target_repo': req.target_repo,
        'manifest_version': req.manifest_version,
        'r22_export_scope_granted': True,
    }
    canonical = json.dumps(manifest_payload, sort_keys=True, separators=(',', ':')).encode('utf-8')
    promotion_hmac = hmac.new(get_validated_signing_secret(), canonical, hashlib.sha256).hexdigest()

    if degraded:
        _f50_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'artifact_id': req.artifact_id,
                'target_repo': req.target_repo,
                'manifest_version': req.manifest_version,
                'r22_export_scope_granted': True,
                'promotion_hmac_sha256': promotion_hmac,
                'sla_within_500ms_degraded_fallback': latency_ms < 500.0,
                'mode': 'degraded_local_manifest_download',
            },
        }

    _f50_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'artifact_id': req.artifact_id,
            'target_repo': req.target_repo,
            'manifest_version': req.manifest_version,
            'r22_export_scope_granted': True,
            'promotion_hmac_sha256': promotion_hmac,
            'sla_within_500ms_degraded_fallback': latency_ms < 500.0,
            'mode': 'promoted_to_target_repo',
        },
    }
