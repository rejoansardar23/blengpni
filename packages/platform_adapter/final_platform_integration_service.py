"""R08-F40: Final Platform Integration service (P3 Kestrel Agentic OS) with HMAC-SHA256 bridge signing."""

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

from packages.platform_adapter.final_platform_integration_schema import (
    PlatformBindingRequest,
)

FEATURE_ID = 'R08-F40'
EVENT_TYPE = 'com.kestrel.r08.final_platform_integration_p3_kestrel_agentic_os.v1'
ALLOWED_REPOS = frozenset({'R03', 'R07', 'R08', 'R11', 'R15', 'R25', 'R38', 'R40'})

_f40_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f40_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f40_degraded: set[str] = set()


class PlatformContractViolationError(ValueError):
    """Raised when a platform binding violates the standalone guarantee or repo allowlist."""


def check_f40_rate_limit(tenant_id: str) -> bool:
    return _f40_rate_limiter.allow(tenant_id)


def evaluate_platform_binding(tenant_id: str, req: PlatformBindingRequest) -> dict[str, Any]:
    started = time.perf_counter()
    if not req.standalone_guarantee:
        raise PlatformContractViolationError('R08 standalone independence guarantee is mandatory')

    normalized_repos: list[str] = []
    for raw_repo in req.participating_repos:
        repo = raw_repo.strip()
        if repo not in ALLOWED_REPOS:
            raise PlatformContractViolationError(f'Unsupported participating repo for platform binding: {raw_repo}')
        normalized_repos.append(repo)

    sorted_repos = sorted(set(normalized_repos))
    degraded = bool(req.simulate_degraded) or (tenant_id in _f40_degraded) or _f40_circuit.is_open(tenant_id)

    binding_payload = {
        'tenant_id': tenant_id,
        'platform_id': req.platform_id,
        'sdk_contract': req.sdk_contract,
        'participating_repos': sorted_repos,
        'standalone_guarantee': True,
    }
    canonical = json.dumps(binding_payload, sort_keys=True, separators=(',', ':')).encode('utf-8')
    binding_sha256 = hashlib.sha256(canonical).hexdigest()
    bridge_hmac = hmac.new(get_validated_signing_secret(), canonical, hashlib.sha256).hexdigest()

    if degraded:
        _f40_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'platform_id': req.platform_id,
                'sdk_contract': req.sdk_contract,
                'participating_repos': sorted_repos,
                'standalone_guarantee': True,
                'binding_sha256': binding_sha256,
                'bridge_hmac_sha256': bridge_hmac,
                'mode': 'degraded_standalone_only_fallback',
            },
        }

    _f40_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'platform_id': req.platform_id,
            'sdk_contract': req.sdk_contract,
            'participating_repos': sorted_repos,
            'standalone_guarantee': True,
            'binding_sha256': binding_sha256,
            'bridge_hmac_sha256': bridge_hmac,
            'mode': 'platform_bridge_active',
        },
    }
