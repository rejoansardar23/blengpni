"""R08-F70: Live Multiplayer Shared Threads (R11 CRDT) domain service."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

from open_webui.services.blengpni_prod_runtime import (
    TenantCircuitBreaker,
    TenantTokenBucketLimiter,
)

from collaboration.multiplayer.live_multiplayer_shared_threads_schema import (
    MultiplayerThreadRequest,
)

FEATURE_ID = 'R08-F70'
EVENT_TYPE = 'com.kestrel.r08.live_multiplayer_shared_threads_r11_crdt.v1'

_f70_rate_limiter = TenantTokenBucketLimiter(capacity=120.0, refill_per_sec=20.0)
_f70_circuit = TenantCircuitBreaker(failure_threshold=5, window_seconds=30.0, recovery_seconds=15.0)
_f70_degraded: set[str] = set()


class ThreadInviteAclError(PermissionError):
    """Raised when a multiplayer room request lacks verified R22 invite ACL authorization."""


def check_f70_rate_limit(tenant_id: str) -> bool:
    return _f70_rate_limiter.allow(tenant_id)


def evaluate_multiplayer_thread(tenant_id: str, req: MultiplayerThreadRequest) -> dict[str, Any]:
    started = time.perf_counter()
    if not req.r22_invite_verified:
        raise ThreadInviteAclError(
            'R22 invite ACL verification is required for multiplayer room access (r22_invite_verified=True)'
        )

    degraded = bool(req.simulate_degraded) or (tenant_id in _f70_degraded) or _f70_circuit.is_open(tenant_id)
    participant_count = len(req.participant_ids)
    sla_under_50ms_sync = req.crdt_sync_ms < 50.0
    crdt_state_sha256 = hashlib.sha256(
        json.dumps(
            {
                'tenant_id': tenant_id,
                'room_id': req.room_id,
                'participant_ids': req.participant_ids,
                'crdt_sync_ms': req.crdt_sync_ms,
                'turn_lock_queue_depth': req.turn_lock_queue_depth,
            },
            sort_keys=True,
            separators=(',', ':'),
        ).encode('utf-8')
    ).hexdigest()

    if degraded:
        _f70_circuit.record_failure(tenant_id)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return {
            'status': 'degraded',
            'degraded': True,
            'latency_ms': latency_ms,
            'result': {
                'room_id': req.room_id,
                'participant_count': participant_count,
                'crdt_sync_ms': req.crdt_sync_ms,
                'sla_under_50ms_sync': sla_under_50ms_sync,
                'turn_lock_queue_depth': req.turn_lock_queue_depth,
                'r22_invite_verified': True,
                'crdt_state_sha256': crdt_state_sha256,
                'mode': 'degraded_fast_polling_fallback',
                'poll_interval_ms': 250,
            },
        }

    _f70_circuit.record_success(tenant_id)
    latency_ms = round((time.perf_counter() - started) * 1000.0, 3)
    return {
        'status': 'completed',
        'degraded': False,
        'latency_ms': latency_ms,
        'result': {
            'room_id': req.room_id,
            'participant_count': participant_count,
            'crdt_sync_ms': req.crdt_sync_ms,
            'sla_under_50ms_sync': sla_under_50ms_sync,
            'turn_lock_queue_depth': req.turn_lock_queue_depth,
            'r22_invite_verified': True,
            'crdt_state_sha256': crdt_state_sha256,
            'mode': 'live_r11_crdt_sync',
        },
    }
