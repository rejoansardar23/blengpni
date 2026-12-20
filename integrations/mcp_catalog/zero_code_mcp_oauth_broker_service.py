"""R08-F44: Zero-Code MCP Server Catalog & OAuth Broker UI service."""

from __future__ import annotations

import base64
import hashlib
import os
import time
from typing import Any

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)
from open_webui.utils.blengpni_auth_guard import get_validated_signing_secret

from integrations.mcp_catalog.zero_code_mcp_oauth_broker_schema import McpOAuthBrokerRequest

FEATURE_ID = 'R08-F44'
EVENT_TYPE = 'com.kestrel.r08.zero_code_mcp_server_catalog_oauth_broker_ui.v1'

_f44_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f44_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f44_degraded: set[str] = set()


def check_f44_rate_limit(tenant_id: str) -> bool:
    return _f44_rate_limiter.allow(tenant_id)


def evaluate_mcp_oauth_broker(tenant_id: str, req: McpOAuthBrokerRequest) -> dict[str, Any]:
    started = time.perf_counter()
    degraded = bool(req.simulate_degraded) or (tenant_id in _f44_degraded) or _f44_circuit.is_open(tenant_id)

    token_bytes = req.oauth_access_token.encode('utf-8')
    token_sha256 = hashlib.sha256(token_bytes).hexdigest()

    key = hashlib.sha256(get_validated_signing_secret() + b':mcp:' + tenant_id.encode('utf-8')).digest()
    nonce = os.urandom(12)
    aad = f'{tenant_id}:{req.server_slug}'.encode()
    ct = AESGCM(key).encrypt(nonce, token_bytes, aad)
    encrypted_token_b64 = base64.b64encode(nonce + ct).decode('ascii')

    normalized_scopes = sorted(set(req.scopes))
    sla_within_60s_connect = req.connect_duration_seconds < 60.0

    result_payload: dict[str, Any] = {
        'server_slug': req.server_slug,
        'oauth_provider': req.oauth_provider,
        'scopes': normalized_scopes,
        'encrypted_token_b64': encrypted_token_b64,
        'token_sha256': token_sha256,
        'cipher': 'AES-256-GCM',
        'plaintext_token_exposed': False,
        'connect_duration_seconds': req.connect_duration_seconds,
        'sla_within_60s_connect': sla_within_60s_connect,
    }

    if degraded:
        _f44_circuit.record_failure(tenant_id)
        result_payload['mode'] = 'degraded_cached_schema_fallback'
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': result_payload,
        }

    _f44_circuit.record_success(tenant_id)
    result_payload['mode'] = 'mcp_oauth_broker_active'
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': result_payload,
    }
