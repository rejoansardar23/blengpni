"""R08-F22: Live SQLAlchemy adapter for R11 CRDT Multiplayer Co-Editing & Presence."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch5_repo import BlengpniBatch5Repository
from sqlalchemy.orm import Session

from collab.crdt.r11_crdt_multiplayer_co_editing_presence_schema import (
    CrdtSyncRequest,
    CrdtSyncUpdateRequest,
)
from collab.crdt.r11_crdt_multiplayer_co_editing_presence_service import (
    FEATURE_ID,
    evaluate_crdt_sync,
)


class CrdtCollabSqlAlchemyAdapter:
    """Production SQLAlchemy persistence adapter (zero in-memory state)."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch5Repository(db, FEATURE_ID)

    def create_snapshot(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: CrdtSyncRequest,
    ) -> tuple[RepoRecord, bool]:
        payload = req.model_dump()
        result, degraded, latency_ms = evaluate_crdt_sync(
            tenant_id=tenant_id,
            doc_id=req.doc_id,
            req=req,
        )
        return self.repo.create_or_replay(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=payload,
            result=result,
            status='degraded' if degraded else 'completed',
            degraded=degraded,
            latency_ms=latency_ms,
            units_consumed=max(1, len(req.deltas)),
        )

    def get_snapshot(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def list_snapshots(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        items = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [i.to_dict() for i in items],
            'count': len(items),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def update_snapshot(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: CrdtSyncUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        doc_id = str(existing.payload.get('doc_id', ''))
        result, degraded, latency_ms = evaluate_crdt_sync(
            tenant_id=tenant_id,
            doc_id=doc_id,
            req=req,
        )
        merged_payload = {
            **existing.payload,
            'base_state_vector': req.base_state_vector,
            'deltas': [op.model_dump() for op in req.deltas],
            'active_editors': list(req.active_editors),
            'simulate_degraded': req.simulate_degraded,
        }
        return self.repo.update_with_optimistic_lock(
            tenant_id=tenant_id,
            actor_id=actor_id,
            record_id=record_id,
            expected_version=req.expected_version,
            payload=merged_payload,
            result=result,
            status='degraded' if degraded else 'completed',
            degraded=degraded,
            latency_ms=latency_ms,
        )

    def delete_snapshot(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {'deleted': True, 'id': record_id, 'feature_id': FEATURE_ID}

    def verify_snapshot(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        return self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
