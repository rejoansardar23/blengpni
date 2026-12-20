"""R08-F52: Hierarchical BYOK & Virtual Department Keys with AES-256-GCM envelope encryption."""

from __future__ import annotations

import base64
import hashlib
import os
import time
import uuid
from typing import Any

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)
from open_webui.utils.blengpni_auth_guard import get_validated_signing_secret

from enterprise.byok.hierarchical_byok_virtual_keys_schema import ByokVirtualKeyRequest

FEATURE_ID = 'R08-F52'
EVENT_TYPE = 'com.kestrel.r08.hierarchical_byok_virtual_department_keys.v1'

_f52_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f52_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f52_degraded: set[str] = set()


class BudgetExceedsParentError(ValueError):
    """Raised when a department budget exceeds the parent organization budget."""


def check_f52_rate_limit(tenant_id: str) -> bool:
    return _f52_rate_limiter.allow(tenant_id)


def encrypt_byok_key(tenant_id: str, department: str, raw_key: str) -> dict[str, str]:
    kek = hashlib.sha256(get_validated_signing_secret() + b':r08-f52-byok-kek').digest()
    nonce = os.urandom(12)
    aad = f'{tenant_id}:{department}'.encode()
    ct = AESGCM(kek).encrypt(nonce, raw_key.encode('utf-8'), aad)
    return {
        'cipher': 'AES-256-GCM',
        'nonce_b64': base64.b64encode(nonce).decode('ascii'),
        'ciphertext_b64': base64.b64encode(ct).decode('ascii'),
        'key_fingerprint_sha256': hashlib.sha256(raw_key.encode('utf-8')).hexdigest(),
    }


def evaluate_byok_virtual_key(tenant_id: str, req: ByokVirtualKeyRequest) -> dict[str, Any]:
    started = time.perf_counter()
    if req.dept_budget_usd > req.org_budget_usd:
        raise BudgetExceedsParentError(
            f'Department budget {req.dept_budget_usd} exceeds parent org budget {req.org_budget_usd}'
        )

    degraded = bool(req.simulate_degraded) or (tenant_id in _f52_degraded) or _f52_circuit.is_open(tenant_id)
    envelope = encrypt_byok_key(tenant_id, req.department, req.raw_provider_key)
    virtual_key_id = f'vk_{req.provider}_{uuid.uuid4().hex[:16]}'

    if degraded:
        _f52_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'virtual_key_id': virtual_key_id,
                'department': req.department,
                'provider': req.provider,
                'dept_budget_usd': req.dept_budget_usd,
                'plaintext_keys_stored': 0,
                **envelope,
                'mode': 'degraded_hot_reload_cache_key',
            },
        }

    _f52_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'virtual_key_id': virtual_key_id,
            'department': req.department,
            'provider': req.provider,
            'dept_budget_usd': req.dept_budget_usd,
            'plaintext_keys_stored': 0,
            **envelope,
            'mode': 'kms_envelope_encrypted_active',
        },
    }
