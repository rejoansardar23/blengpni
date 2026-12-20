"""R08-F62: Live SQLAlchemy adapter for One-Click Thread-to-R41 Deep Notebook Handoff."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch13_repo import BlengpniBatch13Repository
from sqlalchemy.orm import Session

from handoff.notebook.thread_to_notebook_handoff_schema import (
    NotebookHandoffRequest,
    NotebookHandoffUpdateRequest,
)
from handoff.notebook.thread_to_notebook_handoff_service import (
    FEATURE_ID,
    evaluate_notebook_handoff,
)


class NotebookHandoffSqlAlchemyAdapter:
    """Live SQLAlchemy adapter backed by blengpni_notebook_handoff_f62."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch13Repository(db, FEATURE_ID)

    def create_handoff(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: NotebookHandoffRequest,
    ) -> tuple[RepoRecord, bool]:
        eval_out = evaluate_notebook_handoff(tenant_id, req)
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

    def list_handoffs(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        records = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [r.to_dict() for r in records],
            'count': len(records),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def get_handoff(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def update_handoff(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: NotebookHandoffUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        merged = NotebookHandoffRequest(
            thread_id=existing.payload['thread_id'],
            target_notebook_id=req.target_notebook_id,
            presigned_manifest_count=req.presigned_manifest_count,
            acl_preserved=req.acl_preserved,
            transfer_ms=req.transfer_ms,
            simulate_degraded=req.simulate_degraded,
        )
        eval_out = evaluate_notebook_handoff(tenant_id, merged)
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

    def delete_handoff(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {
            'feature_id': FEATURE_ID,
            'deleted': True,
            'id': record_id,
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def verify_handoff(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        res = self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
        res['feature_id'] = FEATURE_ID
        return res
