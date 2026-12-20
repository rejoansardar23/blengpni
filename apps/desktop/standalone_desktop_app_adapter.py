"""R08-F39: Live SQLAlchemy adapter for Standalone Desktop Application."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch8_repo import BlengpniBatch8Repository
from sqlalchemy.orm import Session

from apps.desktop.standalone_desktop_app_schema import (
    DesktopSyncRequest,
    DesktopSyncUpdateRequest,
)
from apps.desktop.standalone_desktop_app_service import (
    FEATURE_ID,
    evaluate_desktop_sync,
)


class DesktopSyncSqlAlchemyAdapter:
    """Live SQLAlchemy adapter backed by Batch 8 repository for R08-F39."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch8Repository(db, FEATURE_ID)

    def create_sync(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: DesktopSyncRequest,
    ) -> tuple[RepoRecord, bool]:
        eval_out = evaluate_desktop_sync(tenant_id, req)
        return self.repo.create_or_replay(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=req.model_dump(),
            result=eval_out['result'],
            status=eval_out['status'],
            degraded=eval_out['degraded'],
            latency_ms=eval_out['latency_ms'],
            units_consumed=max(1, len(req.pending_ops)),
        )

    def list_syncs(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        records = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [r.to_dict() for r in records],
            'count': len(records),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def get_sync(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def update_sync(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: DesktopSyncUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        merged = DesktopSyncRequest(
            device_id=existing.payload['device_id'],
            os_keychain=existing.payload['os_keychain'],
            last_seq=req.last_seq,
            pending_ops=req.pending_ops,
            air_gapped_mode=req.air_gapped_mode,
            simulate_degraded=req.simulate_degraded,
        )
        eval_out = evaluate_desktop_sync(tenant_id, merged)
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

    def delete_sync(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {
            'feature_id': FEATURE_ID,
            'deleted': True,
            'id': record_id,
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def verify_sync(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        res = self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
        res['feature_id'] = FEATURE_ID
        return res
