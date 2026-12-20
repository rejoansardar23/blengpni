"""R08-F31: Declarative GitOps air-gapped Helm/OCI bundle & HMAC-SHA256 SBOM signing."""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)
from open_webui.utils.blengpni_auth_guard import get_validated_signing_secret

from deploy.sovereign.air_gapped_sovereign_docker_helm_bundle_schema import (
    SovereignBundleRequest,
)

FEATURE_ID = 'R08-F31'
EVENT_TYPE = 'com.kestrel.r08.air_gapped_sovereign_docker_helm_bundle.v1'

_f31_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f31_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f31_degraded: set[str] = set()

_PINNED_DIGEST_RE = re.compile(r'^.+@sha256:[0-9a-fA-F]{64}$')


class UnpinnedOciImageError(ValueError):
    """Raised when an air-gapped sovereign bundle contains an image without an immutable sha256 digest."""


def check_f31_rate_limit(tenant_id: str) -> bool:
    return _f31_rate_limiter.allow(tenant_id)


def evaluate_sovereign_bundle(tenant_id: str, req: SovereignBundleRequest) -> dict[str, Any]:
    started = time.perf_counter()
    if req.air_gapped_strict:
        for img in req.oci_images:
            if not _PINNED_DIGEST_RE.match(img.strip()):
                raise UnpinnedOciImageError(f'Air-gapped strict mode requires immutable @sha256:<64-hex> digest: {img}')

    degraded = bool(req.simulate_degraded) or (tenant_id in _f31_degraded) or _f31_circuit.is_open(tenant_id)

    sorted_images = sorted(img.strip() for img in req.oci_images)
    sbom_payload = {
        'tenant_id': tenant_id,
        'release_version': req.release_version,
        'helm_chart': req.helm_chart,
        'oci_images': sorted_images,
        'air_gapped_strict': req.air_gapped_strict,
    }
    canonical = json.dumps(sbom_payload, sort_keys=True, separators=(',', ':')).encode('utf-8')
    sbom_sha256 = hashlib.sha256(canonical).hexdigest()
    sbom_hmac = hmac.new(get_validated_signing_secret(), canonical, hashlib.sha256).hexdigest()
    sla_within_90s_boot = req.estimated_boot_seconds < 90.0

    if degraded:
        _f31_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'release_version': req.release_version,
                'helm_chart': req.helm_chart,
                'pinned_image_count': len(sorted_images),
                'sbom_sha256': sbom_sha256,
                'sbom_hmac_sha256': sbom_hmac,
                'sla_within_90s_boot': sla_within_90s_boot,
                'mode': 'degraded_offline_tarball_manifest',
            },
        }

    _f31_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'release_version': req.release_version,
            'helm_chart': req.helm_chart,
            'pinned_image_count': len(sorted_images),
            'sbom_sha256': sbom_sha256,
            'sbom_hmac_sha256': sbom_hmac,
            'sla_within_90s_boot': sla_within_90s_boot,
            'mode': 'sovereign_gitops_reconciliation_active',
        },
    }
