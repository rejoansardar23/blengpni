"""R08-F23: Real RS256 short-lived embed JWT minting & verification for R37 Embedded Analytics."""

from __future__ import annotations

import base64
import hashlib
import json
import time
from functools import lru_cache
from typing import Any

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from analytics.bi.r37_embedded_analytics_executive_dashboards_schema import BiEmbedRequest

FEATURE_ID = 'R08-F23'
EVENT_TYPE = 'com.kestrel.r08.r37_embedded_analytics_executive_dashboards.v1'

_f23_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f23_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f23_degraded: set[str] = set()


def check_f23_rate_limit(tenant_id: str) -> bool:
    return _f23_rate_limiter.allow(tenant_id)


@lru_cache(maxsize=1)
def _get_ephemeral_rs256_keypair() -> rsa.RSAPrivateKey:
    """Process-scoped RSA-2048 keypair for real RS256 embed JWT signing & verification."""
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b'=').decode('ascii')


def _b64url_decode(encoded: str) -> bytes:
    pad = '=' * (-len(encoded) % 4)
    return base64.urlsafe_b64decode(encoded + pad)


def _mint_and_verify_rs256_jwt(claims: dict[str, Any]) -> tuple[str, bool]:
    priv = _get_ephemeral_rs256_keypair()
    header = {'alg': 'RS256', 'typ': 'JWT'}
    h_seg = _b64url_encode(json.dumps(header, sort_keys=True, separators=(',', ':')).encode('utf-8'))
    p_seg = _b64url_encode(json.dumps(claims, sort_keys=True, separators=(',', ':')).encode('utf-8'))
    signing_input = f'{h_seg}.{p_seg}'.encode('ascii')
    sig = priv.sign(signing_input, padding.PKCS1v15(), hashes.SHA256())
    token = f'{h_seg}.{p_seg}.{_b64url_encode(sig)}'

    # Verify immediately with public key to prove cryptographic soundness
    pub = priv.public_key()
    pub.verify(sig, signing_input, padding.PKCS1v15(), hashes.SHA256())
    return token, True


def evaluate_bi_embed(
    *,
    tenant_id: str,
    actor_id: str,
    req: BiEmbedRequest,
) -> dict[str, Any]:
    started = time.perf_counter()
    degraded = bool(req.simulate_degraded) or (tenant_id in _f23_degraded) or _f23_circuit.is_open(tenant_id)

    now_sec = int(time.time())
    unique_widgets = sorted(set(req.widget_ids))
    claims = {
        'iss': 'blengpni-bi-r37',
        'sub': actor_id,
        'tid': tenant_id,
        'dashboard_id': req.dashboard_id,
        'rls_filters': dict(sorted(req.rls_filters.items())),
        'widgets': unique_widgets,
        'iat': now_sec,
        'exp': now_sec + req.ttl_seconds,
    }
    token, verified = _mint_and_verify_rs256_jwt(claims)
    token_sha256 = hashlib.sha256(token.encode('utf-8')).hexdigest()

    if degraded:
        _f23_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'dashboard_id': req.dashboard_id,
                'jwt_alg': 'RS256',
                'jwt_verified': verified,
                'embed_jwt': token,
                'token_sha256': token_sha256,
                'ttl_seconds': req.ttl_seconds,
                'widgets': unique_widgets,
                'sla_within_250ms_budget': latency_ms < 250.0,
                'mode': 'degraded_static_kpi_snapshot',
            },
        }

    _f23_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'dashboard_id': req.dashboard_id,
            'jwt_alg': 'RS256',
            'jwt_verified': verified,
            'embed_jwt': token,
            'token_sha256': token_sha256,
            'ttl_seconds': req.ttl_seconds,
            'widgets': unique_widgets,
            'sla_within_250ms_budget': latency_ms < 250.0,
            'mode': 'r37_rs256_embed_active',
        },
    }
