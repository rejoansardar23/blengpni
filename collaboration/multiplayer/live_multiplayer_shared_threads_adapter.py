"""R08-F70: Live SQLAlchemy adapter for Live Multiplayer Shared Threads (R11 CRDT)."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch14_repo import BlengpniBatch14Repository
from sqlalchemy.orm import Session

from collaboration.multiplayer.live_multiplayer_shared_threads_schema import (
    MultiplayerThreadRequest,
    MultiplayerThreadUpdateRequest,
)
from collaboration.multiplayer.live_multiplayer_shared_threads_service import (
    FEATURE_ID,
    evaluate_multiplayer_thread,
)


class MultiplayerThreadSqlAlchemyAdapter:
    """Live SQLAlchemy adapter backed by blengpni_multiplayer_crdt_f70."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch14Repository(db, FEATURE_ID)

    def create_room(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: MultiplayerThreadRequest,
    ) -> tuple[RepoRecord, bool]:
        eval_out = evaluate_multiplayer_thread(tenant_id, req)
        return self.repo.create_or_replay(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=req.model_dump(),
            result=eval_out['result'],
            status=eval_out['status'],
            degraded=eval_out['degraded'],
            latency_ms=eval_out['latency_ms'],
            units_consumed=1,
        )

    def list_rooms(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        records = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [r.to_dict() for r in records],
            'count': len(records),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def get_room(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def update_room(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: MultiplayerThreadUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        merged = MultiplayerThreadRequest(
            room_id=existing.payload['room_id'],
            participant_ids=req.participant_ids,
            crdt_sync_ms=req.crdt_sync_ms,
            turn_lock_queue_depth=req.turn_lock_queue_depth,
            r22_invite_verified=req.r22_invite_verified,
            simulate_degraded=req.simulate_degraded,
        )
        eval_out = evaluate_multiplayer_thread(tenant_id, merged)
        return self.repo.update_with_optimistic_lock(
            tenant_id=tenant_id,
            actor_id=actor_id,
            record_id=record_id,
            expected_version=req.expected_version,
            payload=merged.model_dump(),
            result=eval_out['result'],
            status=eval_out['status'],
            degraded=eval_out['degraded'],
            latency_ms=eval_out['latency_ms'],
        )

    def delete_room(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {
            'feature_id': FEATURE_ID,
            'deleted': True,
            'id': record_id,
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def verify_room(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        res = self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
        res['feature_id'] = FEATURE_ID
        return res
