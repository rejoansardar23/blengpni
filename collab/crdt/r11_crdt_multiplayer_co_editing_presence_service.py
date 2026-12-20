"""R08-F22: R11 CRDT Multiplayer Co-Editing & Presence service.

Implements:
- Component-wise max state-vector merge across base_state_vector and incoming CRDT deltas
- Deterministic delta ordering by (lamport_ts, client_id, op_id) -> ordered_op_ids
- Deduplicated sorted presence_roster combining active_editors and delta client_ids
- Real SHA-256 snapshot digest (64-char hex)
- Per-tenant sliding-window circuit breaker, token-bucket rate limiter, and degraded-mode set
- Server-measured time.perf_counter() latency_ms, sla_within_40ms_budget, and fast <500ms degraded local-buffer fallback
"""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from collab.crdt.r11_crdt_multiplayer_co_editing_presence_schema import (
    CrdtSyncRequest,
    CrdtSyncUpdateRequest,
)

FEATURE_ID = 'R08-F22'
EVENT_TYPE = 'com.kestrel.r08.r11_crdt_multiplayer_co_editing_presence.v1'
SLA_SYNC_BUDGET_MS = 40.0
SLA_DEGRADED_FALLBACK_MS = 500.0

_circuit_breaker = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_degraded_tenants: set[str] = set()


def reset_f22_runtime_guards() -> None:
    _circuit_breaker._failures.clear()
    _circuit_breaker._opened_at.clear()
    _rate_limiter._buckets.clear()
    _degraded_tenants.clear()


def set_f22_tenant_degraded(tenant_id: str, enabled: bool) -> None:
    if enabled:
        _degraded_tenants.add(tenant_id)
    else:
        _degraded_tenants.discard(tenant_id)


def check_f22_rate_limit(tenant_id: str) -> bool:
    return _rate_limiter.allow(tenant_id)


def _compute_snapshot_sha256(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(',', ':')).encode('utf-8')
    return hashlib.sha256(canonical).hexdigest()


def evaluate_crdt_sync(
    *,
    tenant_id: str,
    doc_id: str,
    req: CrdtSyncRequest | CrdtSyncUpdateRequest,
) -> tuple[dict[str, Any], bool, float]:
    """Merge CRDT state vector, deterministically order deltas, compute presence roster, and hash snapshot."""
    t0 = time.perf_counter()
    degraded = bool(req.simulate_degraded) or _circuit_breaker.is_open(tenant_id) or (tenant_id in _degraded_tenants)

    merged_state_vector: dict[str, int] = dict(req.base_state_vector)
    ordered_deltas = sorted(req.deltas, key=lambda op: (op.lamport_ts, op.client_id, op.op_id))
    ordered_op_ids: list[str] = []

    roster_set: set[str] = {editor.strip() for editor in req.active_editors if editor.strip()}
    for op in ordered_deltas:
        prev = merged_state_vector.get(op.client_id, 0)
        merged_state_vector[op.client_id] = max(prev, op.lamport_ts)
        ordered_op_ids.append(op.op_id)
        if op.client_id.strip():
            roster_set.add(op.client_id.strip())

    presence_roster = sorted(roster_set)
    ordered_state_vector = dict(sorted(merged_state_vector.items()))

    digest_payload: dict[str, Any] = {
        'feature_id': FEATURE_ID,
        'tenant_id': tenant_id,
        'doc_id': doc_id,
        'merged_state_vector': ordered_state_vector,
        'ordered_op_ids': ordered_op_ids,
        'presence_roster': presence_roster,
        'deltas': [op.model_dump() for op in ordered_deltas],
    }
    snapshot_sha256 = _compute_snapshot_sha256(digest_payload)

    if degraded:
        _circuit_breaker.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        return (
            {
                'feature_id': FEATURE_ID,
                'doc_id': doc_id,
                'merged_state_vector': ordered_state_vector,
                'ordered_op_ids': ordered_op_ids,
                'delta_count': len(ordered_deltas),
                'presence_roster': presence_roster,
                'active_editor_count': len(presence_roster),
                'snapshot_sha256': snapshot_sha256,
                'sla_within_40ms_budget': latency_ms < SLA_SYNC_BUDGET_MS,
                'sla_target_ms': SLA_SYNC_BUDGET_MS,
                'degraded_fallback_budget_ms': SLA_DEGRADED_FALLBACK_MS,
                'local_buffer_active': True,
                'mode': 'degraded_local_buffer_fallback',
            },
            True,
            latency_ms,
        )

    _circuit_breaker.record_success(tenant_id)
    _degraded_tenants.discard(tenant_id)
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    return (
        {
            'feature_id': FEATURE_ID,
            'doc_id': doc_id,
            'merged_state_vector': ordered_state_vector,
            'ordered_op_ids': ordered_op_ids,
            'delta_count': len(ordered_deltas),
            'presence_roster': presence_roster,
            'active_editor_count': len(presence_roster),
            'snapshot_sha256': snapshot_sha256,
            'sla_within_40ms_budget': latency_ms < SLA_SYNC_BUDGET_MS,
            'sla_target_ms': SLA_SYNC_BUDGET_MS,
            'degraded_fallback_budget_ms': SLA_DEGRADED_FALLBACK_MS,
            'local_buffer_active': False,
            'mode': 'crdt_multiplayer_sync_active',
        },
        False,
        latency_ms,
    )
