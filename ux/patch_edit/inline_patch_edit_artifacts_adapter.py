"""R08-F48: Live SQLAlchemy adapter for Inline Patch-Edit & Commenting on Artifacts."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch10_repo import BlengpniBatch10Repository
from sqlalchemy.orm import Session

from ux.patch_edit.inline_patch_edit_artifacts_schema import (
    ArtifactPatchEditRequest,
    ArtifactPatchEditUpdateRequest,
)
from ux.patch_edit.inline_patch_edit_artifacts_service import (
    FEATURE_ID,
    evaluate_artifact_patch,
)


class ArtifactPatchEditSqlAlchemyAdapter:
    """Live SQLAlchemy adapter backed by Batch 10 repository for R08-F48."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch10Repository(db, FEATURE_ID)

    def create_patch(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: ArtifactPatchEditRequest,
    ) -> tuple[RepoRecord, bool]:
        eval_out = evaluate_artifact_patch(tenant_id, req)
        return self.repo.create_or_replay(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=req.model_dump(),
            result=eval_out['result'],
            status=eval_out['status'],
            degraded=eval_out['degraded'],
            latency_ms=eval_out['latency_ms'],
            units_consumed=max(1, req.end_line - req.start_line + 1),
        )

    def list_patches(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        records = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [r.to_dict() for r in records],
            'count': len(records),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def get_patch(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def update_patch(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: ArtifactPatchEditUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        merged = ArtifactPatchEditRequest(
            artifact_id=existing.payload['artifact_id'],
            source_text=existing.payload['source_text'],
            start_line=req.start_line,
            end_line=req.end_line,
            replacement_text=req.replacement_text,
            comment=req.comment,
            simulate_degraded=req.simulate_degraded,
        )
        eval_out = evaluate_artifact_patch(tenant_id, merged)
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

    def delete_patch(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {
            'feature_id': FEATURE_ID,
            'deleted': True,
            'id': record_id,
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def verify_patch(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        res = self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
        res['feature_id'] = FEATURE_ID
        return res
