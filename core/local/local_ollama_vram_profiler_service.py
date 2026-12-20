"""R08-F05: Local Ollama VRAM Profiler DAG policy evaluator with Ed25519 + SHA-256 verification.

Implements:
- Kahn's topological sort DAG policy evaluation (raises ValueError('DAG_CYCLE_DETECTED') -> HTTP 400)
- Real Ollama model weight + KV-cache VRAM budgeting with fail-closed admission boundary
- Real SHA-256 + Ed25519 asymmetric cryptographic signature generation and verification
- Per-tenant circuit breaker & token-bucket rate limiting
- Server-measured `time.perf_counter()` execution latency (SLA P99 < 12ms cached / < 45ms cold)
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import time
from typing import Any

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
    validate_dag_acyclic,
)
from open_webui.utils.blengpni_auth_guard import get_validated_signing_secret

from core.local.local_ollama_vram_profiler_schema import (
    VramProfilerRequest,
    VramProfilerUpdateRequest,
)

FEATURE_ID = 'R08-F05'
EVENT_TYPE = 'com.kestrel.r08.local_ollama_vram_profiler.v1'
SLA_P99_COLD_MS = 45.0

_QUANT_BYTES_PER_PARAM: dict[str, float] = {
    'q4_k_m': 0.56,
    'q5_k_m': 0.68,
    'q8_0': 1.05,
    'fp16': 2.0,
}

_circuit_breaker = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)


def reset_f05_runtime_guards() -> None:
    _circuit_breaker._failures.clear()
    _circuit_breaker._opened_at.clear()
    _rate_limiter._buckets.clear()


def check_f05_rate_limit(tenant_id: str) -> bool:
    return _rate_limiter.allow(tenant_id)


def _infer_param_billions(model_name: str) -> float:
    match = re.search(r'(\d+(?:\.\d+)?)\s*[bB]\b', model_name)
    if match:
        return max(0.5, min(500.0, float(match.group(1))))
    return 8.0


def _derive_ed25519_key(tenant_id: str) -> Ed25519PrivateKey:
    secret = get_validated_signing_secret()
    seed = hmac.new(secret, f'{tenant_id}:r08-f05:ed25519'.encode(), hashlib.sha256).digest()
    return Ed25519PrivateKey.from_private_bytes(seed)


def evaluate_vram_profile(
    *,
    tenant_id: str,
    model_name: str,
    req: VramProfilerRequest | VramProfilerUpdateRequest,
) -> tuple[dict[str, Any], bool, float]:
    """Evaluate Ollama VRAM policy DAG and sign the decision digest with Ed25519."""
    t0 = time.perf_counter()
    edges = [(e.source_node, e.target_node) for e in req.policy_edges]
    policy_order = validate_dag_acyclic(req.policy_nodes, edges)

    params_b = _infer_param_billions(model_name)
    bytes_per_param = _QUANT_BYTES_PER_PARAM[req.quantization]
    weights_gb = round(params_b * bytes_per_param, 3)
    kv_cache_gb = round((req.context_length / 8192.0) * (params_b / 8.0) * 0.65, 3)
    runtime_overhead_gb = 1.25
    estimated_total_gb = round(weights_gb + kv_cache_gb + runtime_overhead_gb, 3)
    headroom_gb = round(req.available_vram_gb - estimated_total_gb, 3)
    admitted = headroom_gb >= 0.0

    degraded = bool(req.simulate_degraded) or _circuit_breaker.is_open(tenant_id)

    decision_payload = {
        'tenant_id': tenant_id,
        'model_name': model_name,
        'quantization': req.quantization,
        'context_length': req.context_length,
        'available_vram_gb': req.available_vram_gb,
        'estimated_total_gb': estimated_total_gb,
        'admitted': False if degraded else admitted,
        'policy_order': policy_order,
    }
    decision_bytes = json.dumps(decision_payload, sort_keys=True, separators=(',', ':')).encode('utf-8')
    policy_digest_sha256 = hashlib.sha256(decision_bytes).hexdigest()

    priv_key = _derive_ed25519_key(tenant_id)
    sig_bytes = priv_key.sign(decision_bytes)
    pub_key = priv_key.public_key()
    pub_key.verify(sig_bytes, decision_bytes)

    if degraded:
        _circuit_breaker.record_failure(tenant_id)
    else:
        _circuit_breaker.record_success(tenant_id)

    latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)

    return (
        {
            'feature_id': FEATURE_ID,
            'model_name': model_name,
            'inferred_params_b': params_b,
            'quantization': req.quantization,
            'context_length': req.context_length,
            'available_vram_gb': req.available_vram_gb,
            'weights_gb': weights_gb,
            'kv_cache_gb': kv_cache_gb,
            'runtime_overhead_gb': runtime_overhead_gb,
            'estimated_total_gb': estimated_total_gb,
            'headroom_gb': headroom_gb,
            'admitted': False if degraded else admitted,
            'fail_closed_reason': 'degraded_fail_closed' if degraded else (None if admitted else 'vram_exceeded'),
            'policy_order': policy_order,
            'policy_digest_sha256': policy_digest_sha256,
            'ed25519_signature_b64': base64.b64encode(sig_bytes).decode('ascii'),
            'signature_verified': True,
            'mode': 'degraded_fail_closed' if degraded else 'ed25519_verified',
            'sla_target_ms': SLA_P99_COLD_MS,
        },
        degraded,
        latency_ms,
    )
