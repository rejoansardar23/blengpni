"""R08-F08: Air-Gapped Sovereign AI Bundle ABI manifest evaluator with Ed25519 + SHA-256 verification.

Implements:
- Air-gapped zero-egress invariant enforcement (raises ValueError('AIR_GAP_EGRESS_FORBIDDEN') -> HTTP 400)
- Real SHA-256 + Ed25519 asymmetric cryptographic signature generation and verification for ABI manifests
- Per-tenant circuit breaker & token-bucket rate limiting
- Server-measured `time.perf_counter()` execution latency (SLA cold start < 20ms)
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from typing import Any

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)
from open_webui.utils.blengpni_auth_guard import get_validated_signing_secret

from core.air_gapped.air_gapped_sovereign_ai_bundle_schema import (
    SovereignBundleRequest,
    SovereignBundleUpdateRequest,
)

FEATURE_ID = 'R08-F08'
EVENT_TYPE = 'com.kestrel.r08.air_gapped_sovereign_ai_bundle.v1'
SLA_COLD_START_MS = 20.0

_circuit_breaker = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)


def reset_f08_runtime_guards() -> None:
    _circuit_breaker._failures.clear()
    _circuit_breaker._opened_at.clear()
    _rate_limiter._buckets.clear()


def check_f08_rate_limit(tenant_id: str) -> bool:
    return _rate_limiter.allow(tenant_id)


def _derive_ed25519_key(tenant_id: str) -> Ed25519PrivateKey:
    secret = get_validated_signing_secret()
    seed = hmac.new(secret, f'{tenant_id}:r08-f08:ed25519'.encode(), hashlib.sha256).digest()
    return Ed25519PrivateKey.from_private_bytes(seed)


def evaluate_sovereign_bundle(
    *,
    tenant_id: str,
    bundle_name: str,
    req: SovereignBundleRequest | SovereignBundleUpdateRequest,
) -> tuple[dict[str, Any], bool, float]:
    """Enforce air-gapped invariant and sign the sovereign bundle ABI manifest digest with Ed25519."""
    t0 = time.perf_counter()

    if req.egress_allowed:
        raise ValueError('AIR_GAP_EGRESS_FORBIDDEN')

    normalized_capabilities = sorted({c.strip() for c in req.capabilities if c.strip()})
    if not normalized_capabilities:
        raise ValueError('AIR_GAP_CAPABILITIES_REQUIRED')

    degraded = bool(req.simulate_degraded) or _circuit_breaker.is_open(tenant_id)

    manifest_payload = {
        'tenant_id': tenant_id,
        'bundle_name': bundle_name,
        'abi_version': req.abi_version,
        'cpu_quota_millicores': req.cpu_quota_millicores,
        'memory_quota_mb': req.memory_quota_mb,
        'capabilities': normalized_capabilities,
        'egress_allowed': False,
        'air_gapped': True,
        'sandbox_admitted': not degraded,
    }
    manifest_bytes = json.dumps(manifest_payload, sort_keys=True, separators=(',', ':')).encode('utf-8')
    abi_manifest_digest_sha256 = hashlib.sha256(manifest_bytes).hexdigest()

    priv_key = _derive_ed25519_key(tenant_id)
    sig_bytes = priv_key.sign(manifest_bytes)
    pub_key = priv_key.public_key()
    pub_key.verify(sig_bytes, manifest_bytes)

    if degraded:
        _circuit_breaker.record_failure(tenant_id)
    else:
        _circuit_breaker.record_success(tenant_id)

    latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)

    return (
        {
            'feature_id': FEATURE_ID,
            'bundle_name': bundle_name,
            'abi_version': req.abi_version,
            'cpu_quota_millicores': req.cpu_quota_millicores,
            'memory_quota_mb': req.memory_quota_mb,
            'capabilities': normalized_capabilities,
            'egress_allowed': False,
            'air_gapped': True,
            'sandbox_admitted': not degraded,
            'fail_closed_reason': 'degraded_fail_closed' if degraded else None,
            'abi_manifest_digest_sha256': abi_manifest_digest_sha256,
            'ed25519_signature_b64': base64.b64encode(sig_bytes).decode('ascii'),
            'signature_verified': True,
            'mode': 'degraded_fail_closed' if degraded else 'ed25519_verified',
            'sla_target_ms': SLA_COLD_START_MS,
        },
        degraded,
        latency_ms,
    )
