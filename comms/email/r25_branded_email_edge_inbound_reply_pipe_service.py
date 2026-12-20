"""R08-F26: Domain logic for R25 Branded Email Edge & Inbound Reply Pipe."""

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

from comms.email.r25_branded_email_edge_inbound_reply_pipe_schema import (
    EmailEdgeDispatchRequest,
)

FEATURE_ID = 'R08-F26'
EVENT_TYPE = 'com.kestrel.r08.r25_branded_email_edge_inbound_reply_pipe.v1'

_f26_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f26_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f26_degraded: set[str] = set()


class MtaStsPolicyViolationError(ValueError):
    """Raised when MTA-STS enforce mode is paired with tls_required=False."""


def check_f26_rate_limit(tenant_id: str) -> bool:
    return _f26_rate_limiter.allow(tenant_id)


def _hmac_sha256_hex(payload: dict[str, Any]) -> str:
    secret = get_validated_signing_secret()
    canonical = json.dumps(payload, sort_keys=True, separators=(',', ':')).encode('utf-8')
    return hmac.new(secret, canonical, hashlib.sha256).hexdigest()


def evaluate_email_dispatch(tenant_id: str, req: EmailEdgeDispatchRequest) -> dict[str, Any]:
    started = time.perf_counter()
    if req.mta_sts_mode == 'enforce' and not req.tls_required:
        raise MtaStsPolicyViolationError('MTA-STS enforce mode requires tls_required=True')

    degraded = bool(req.simulate_degraded) or (tenant_id in _f26_degraded) or _f26_circuit.is_open(tenant_id)

    body_sha256 = hashlib.sha256(req.body_text.encode('utf-8')).hexdigest()
    dkim_sig = _hmac_sha256_hex(
        {
            'tenant_id': tenant_id,
            'sender_domain': req.sender_domain,
            'recipient_email': req.recipient_email,
            'subject': req.subject,
            'body_sha256': body_sha256,
        }
    )
    reply_token = _hmac_sha256_hex(
        {
            'tenant_id': tenant_id,
            'thread_id': req.thread_id,
            'sender_domain': req.sender_domain,
        }
    )

    if degraded:
        _f26_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'sender_domain': req.sender_domain,
                'thread_id': req.thread_id,
                'mta_sts_mode': req.mta_sts_mode,
                'tls_required': req.tls_required,
                'dkim_hmac_sha256': dkim_sig,
                'reply_token_hmac': reply_token,
                'reply_to_address': f'reply+{reply_token[:16]}@{req.sender_domain}',
                'sla_within_120ms_enqueue': latency_ms < 120.0,
                'mode': 'degraded_deferred_relay_queue',
            },
        }

    _f26_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'sender_domain': req.sender_domain,
            'thread_id': req.thread_id,
            'mta_sts_mode': req.mta_sts_mode,
            'tls_required': req.tls_required,
            'dkim_hmac_sha256': dkim_sig,
            'reply_token_hmac': reply_token,
            'reply_to_address': f'reply+{reply_token[:16]}@{req.sender_domain}',
            'sla_within_120ms_enqueue': latency_ms < 120.0,
            'mode': 'r25_dkim_mta_sts_relay_active',
        },
    }
