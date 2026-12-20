"""R08-F37: Cross-org capability handshake & HMAC-SHA256 federated lease signing."""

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

from enterprise.federation.cross_org_federated_sharing_data_marketplace_schema import (
    FederationHandshakeRequest,
)

FEATURE_ID = 'R08-F37'
EVENT_TYPE = 'com.kestrel.r08.cross_org_federated_sharing_data_marketplace.v1'

_f37_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f37_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f37_degraded: set[str] = set()


class CapabilityNegotiationError(ValueError):
    """Raised when offered and peer capabilities have no common intersection."""


def check_f37_rate_limit(tenant_id: str) -> bool:
    return _f37_rate_limiter.allow(tenant_id)


def evaluate_federation_handshake(tenant_id: str, req: FederationHandshakeRequest) -> dict[str, Any]:
    started = time.perf_counter()
    negotiated = sorted(set(req.offered_capabilities) & set(req.peer_capabilities))
    if not negotiated:
        raise CapabilityNegotiationError(f'No overlapping capabilities negotiated with peer org {req.peer_org_id}')

    degraded = bool(req.simulate_degraded) or (tenant_id in _f37_degraded) or _f37_circuit.is_open(tenant_id)
    lease_payload = {
        'tenant_id': tenant_id,
        'peer_org_id': req.peer_org_id,
        'negotiated_capabilities': negotiated,
    }
    canonical = json.dumps(lease_payload, sort_keys=True, separators=(',', ':')).encode('utf-8')
    lease_hmac = hmac.new(get_validated_signing_secret(), canonical, hashlib.sha256).hexdigest()

    if degraded:
        _f37_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'peer_org_id': req.peer_org_id,
                'negotiated_capabilities': negotiated,
                'federation_lease_hmac_sha256': lease_hmac,
                'sla_within_50ms_negotiation': latency_ms < 50.0,
                'mode': 'degraded_read_only_federation',
            },
        }

    _f37_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'peer_org_id': req.peer_org_id,
            'negotiated_capabilities': negotiated,
            'federation_lease_hmac_sha256': lease_hmac,
            'sla_within_50ms_negotiation': latency_ms < 50.0,
            'mode': 'federated_marketplace_active',
        },
    }
