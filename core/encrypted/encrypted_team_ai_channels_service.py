"""R08-F03: Encrypted Team AI Channels conflict-free delta reconciliation service.

Implements:
- Deterministic Lamport + vector-clock causal ordering (merge max per node, sort by
  `(lamport_ts, sender_id, event_id)`, deduplicate by `event_id`)
- Deterministic snapshot compaction when reconciled delta count >= `compaction_threshold`
- Real AES-256-GCM sealing of compacted snapshots using HMAC-SHA256 derived key from
  `get_validated_signing_secret()`
- Per-tenant circuit breaker & token-bucket rate limiting (zero cross-tenant state bleed)
- Server-measured `time.perf_counter()` execution latency
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from collections.abc import Sequence
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
    aes256_gcm_encrypt,
)
from open_webui.utils.blengpni_auth_guard import get_validated_signing_secret

from core.encrypted.encrypted_team_ai_channels_schema import (
    ChannelDeltaEvent,
    EncryptedChannelRequest,
    EncryptedChannelUpdateRequest,
)

FEATURE_ID = 'R08-F03'
EVENT_TYPE = 'com.kestrel.r08.encrypted_team_ai_channels.v1'
SLA_P95_MS = 45.0

_circuit_breaker = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)


def reset_f03_runtime_guards() -> None:
    """Reset per-tenant guards (for isolated test suites)."""
    _circuit_breaker._failures.clear()
    _circuit_breaker._opened_at.clear()
    _rate_limiter._buckets.clear()


def check_f03_rate_limit(tenant_id: str) -> bool:
    return _rate_limiter.allow(tenant_id)


def _derive_channel_snapshot_key(tenant_id: str, channel_name: str, lamport_head: int) -> bytes:
    secret = get_validated_signing_secret()
    context = f'{tenant_id}:{channel_name}:{lamport_head}:r08-f03-channel'.encode()
    return hmac.new(secret, context, hashlib.sha256).digest()


def _reconcile_ordered_deltas(
    deltas: Sequence[ChannelDeltaEvent],
) -> tuple[list[ChannelDeltaEvent], dict[str, int], int, int]:
    """Sort deltas deterministically, deduplicate by event_id, and merge vector clocks."""
    sorted_deltas = sorted(deltas, key=lambda d: (d.lamport_ts, d.sender_id, d.event_id))
    ordered: list[ChannelDeltaEvent] = []
    seen_ids: set[str] = set()
    merged_vc: dict[str, int] = {}

    for delta in sorted_deltas:
        for node_id, clock_val in delta.vector_clock.items():
            prev = merged_vc.get(node_id, 0)
            merged_vc[node_id] = max(prev, int(clock_val))
        if delta.event_id in seen_ids:
            continue
        seen_ids.add(delta.event_id)
        ordered.append(delta)

    canonical_vc = dict(sorted(merged_vc.items()))
    lamport_head = max((d.lamport_ts for d in ordered), default=0)
    deduplicated_count = len(sorted_deltas) - len(ordered)
    return ordered, canonical_vc, lamport_head, deduplicated_count


def reconcile_channel_deltas(
    *,
    tenant_id: str,
    channel_name: str,
    req: EncryptedChannelRequest | EncryptedChannelUpdateRequest,
    prior_deltas: Sequence[ChannelDeltaEvent] | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]], bool, float]:
    """Reconcile channel deltas with causal ordering, optional compaction, and AES-256-GCM sealing.

    Returns `(result_dict, reconciled_deltas_dicts, degraded, latency_ms)`.
    """
    t0 = time.perf_counter()
    combined = list(prior_deltas or ()) + list(req.deltas)
    ordered, merged_vc, lamport_head, deduplicated_count = _reconcile_ordered_deltas(combined)
    ordered_event_ids = [d.event_id for d in ordered]
    reconciled_deltas = [d.model_dump() for d in ordered]

    causal_material = json.dumps(
        {
            'tenant_id': tenant_id,
            'channel_name': channel_name,
            'lamport_head': lamport_head,
            'vector_clock': merged_vc,
            'deltas': reconciled_deltas,
        },
        sort_keys=True,
        separators=(',', ':'),
    ).encode('utf-8')
    causal_digest = hashlib.sha256(causal_material).hexdigest()

    compacted = len(ordered) >= req.compaction_threshold
    snapshot_bytes = json.dumps(
        {
            'channel_name': channel_name,
            'lamport_head': lamport_head,
            'vector_clock': merged_vc,
            'delta_count': len(ordered),
            'ordered_event_ids': ordered_event_ids,
            'causal_digest': causal_digest,
        },
        sort_keys=True,
        separators=(',', ':'),
    ).encode('utf-8')
    snapshot_digest = hashlib.sha256(snapshot_bytes).hexdigest() if compacted else None

    degraded = bool(req.simulate_degraded) or _circuit_breaker.is_open(tenant_id)
    if degraded:
        _circuit_breaker.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        degraded_snapshot = hashlib.sha256(f'degraded:{snapshot_digest}'.encode()).hexdigest() if compacted else None
        return (
            {
                'feature_id': FEATURE_ID,
                'channel_name': channel_name,
                'delta_count': len(ordered),
                'deduplicated_count': deduplicated_count,
                'ordered_event_ids': ordered_event_ids,
                'lamport_head': lamport_head,
                'vector_clock': merged_vc,
                'causal_digest': causal_digest,
                'compaction_threshold': req.compaction_threshold,
                'compacted': compacted,
                'snapshot_digest': degraded_snapshot,
                'sealed_snapshot': None,
                'mode': 'degraded_fallback',
                'sla_target_ms': SLA_P95_MS,
            },
            reconciled_deltas,
            True,
            latency_ms,
        )

    sealed_snapshot: dict[str, str] | None = None
    if compacted:
        snapshot_key = _derive_channel_snapshot_key(tenant_id, channel_name, lamport_head)
        aad = f'{tenant_id}:{channel_name}:{lamport_head}'.encode()
        sealed_snapshot = aes256_gcm_encrypt(snapshot_bytes, snapshot_key, aad=aad)

    _circuit_breaker.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)

    return (
        {
            'feature_id': FEATURE_ID,
            'channel_name': channel_name,
            'delta_count': len(ordered),
            'deduplicated_count': deduplicated_count,
            'ordered_event_ids': ordered_event_ids,
            'lamport_head': lamport_head,
            'vector_clock': merged_vc,
            'causal_digest': causal_digest,
            'compaction_threshold': req.compaction_threshold,
            'compacted': compacted,
            'snapshot_digest': snapshot_digest,
            'sealed_snapshot': sealed_snapshot,
            'mode': 'crdt_compacted' if compacted else 'crdt_active',
            'sla_target_ms': SLA_P95_MS,
        },
        reconciled_deltas,
        False,
        latency_ms,
    )
