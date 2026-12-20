"""R08-F13: R03 CloudEvents & Durable Workflow Bridge service.

Implements:
- CloudEvents 1.0 structured envelope generation for durable n8n workflow triggers
- HMAC-SHA256 envelope signing using validated server-side signing secret
- Deterministic exponential outbox retry delay calculation
- Per-tenant sliding-window circuit breaker & token-bucket rate limiter
- Server-measured `time.perf_counter()` enqueue latency (SLA < 50ms)
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
    build_cloudevent,
)
from open_webui.utils.blengpni_auth_guard import get_validated_signing_secret

from integrations.n8n.r03_cloudevents_durable_workflow_bridge_schema import (
    WorkflowOutboxRequest,
    WorkflowOutboxUpdateRequest,
)

FEATURE_ID = 'R08-F13'
EVENT_TYPE = 'com.kestrel.r08.r03_cloudevents_durable_workflow_bridge.v1'
SLA_ENQUEUE_MS = 50.0

_circuit_breaker = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)


def reset_f13_runtime_guards() -> None:
    _circuit_breaker._failures.clear()
    _circuit_breaker._opened_at.clear()
    _rate_limiter._buckets.clear()


def check_f13_rate_limit(tenant_id: str) -> bool:
    return _rate_limiter.allow(tenant_id)


def compute_outbox_retry_delay_ms(delivery_attempt: int) -> int:
    """Compute deterministic bounded exponential retry delay in milliseconds."""
    attempt = max(1, min(10, int(delivery_attempt)))
    return min(60_000, 500 * (2 ** (attempt - 1)))


def _sign_cloudevent(envelope: dict[str, Any]) -> str:
    canonical = json.dumps(envelope, sort_keys=True, separators=(',', ':')).encode('utf-8')
    secret = get_validated_signing_secret()
    return hmac.new(secret, canonical, hashlib.sha256).hexdigest()


def enqueue_workflow_cloudevent(
    *,
    tenant_id: str,
    workflow_id: str,
    req: WorkflowOutboxRequest | WorkflowOutboxUpdateRequest,
) -> tuple[dict[str, Any], bool, float]:
    """Build and sign a CloudEvents 1.0 durable outbox entry for n8n workflow delivery."""
    t0 = time.perf_counter()
    degraded = bool(req.simulate_degraded) or _circuit_breaker.is_open(tenant_id)
    retry_delay_ms = compute_outbox_retry_delay_ms(req.delivery_attempt)

    envelope = build_cloudevent(
        event_type=req.event_type,
        source=f'/api/v2/blengpni/workflow-bridge/{workflow_id}',
        tenant_id=tenant_id,
        data={
            'workflow_id': workflow_id,
            'delivery_attempt': req.delivery_attempt,
            'payload_data': dict(req.payload_data),
        },
    )
    signature_hmac_sha256 = _sign_cloudevent(envelope)

    if degraded:
        _circuit_breaker.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        return (
            {
                'feature_id': FEATURE_ID,
                'workflow_id': workflow_id,
                'cloudevent': envelope,
                'signature_alg': 'HMAC-SHA256',
                'signature_hmac_sha256': signature_hmac_sha256,
                'delivery_attempt': req.delivery_attempt,
                'retry_delay_ms': retry_delay_ms,
                'outbox_state': 'deferred_retry',
                'mode': 'degraded_outbox_buffered',
                'sla_target_ms': SLA_ENQUEUE_MS,
            },
            True,
            latency_ms,
        )

    _circuit_breaker.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    return (
        {
            'feature_id': FEATURE_ID,
            'workflow_id': workflow_id,
            'cloudevent': envelope,
            'signature_alg': 'HMAC-SHA256',
            'signature_hmac_sha256': signature_hmac_sha256,
            'delivery_attempt': req.delivery_attempt,
            'retry_delay_ms': retry_delay_ms,
            'outbox_state': 'enqueued',
            'mode': 'outbox_signed_active',
            'sla_target_ms': SLA_ENQUEUE_MS,
        },
        False,
        latency_ms,
    )
