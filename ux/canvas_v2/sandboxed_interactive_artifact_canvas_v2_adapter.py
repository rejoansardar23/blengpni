"""R08-F47: Live SQLAlchemy adapter for Sandboxed Interactive Artifact Canvas v2."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch10_repo import BlengpniBatch10Repository
from sqlalchemy.orm import Session

from ux.canvas_v2.sandboxed_interactive_artifact_canvas_v2_schema import (
    ArtifactCanvasRequest,
    ArtifactCanvasUpdateRequest,
)
from ux.canvas_v2.sandboxed_interactive_artifact_canvas_v2_service import (
    FEATURE_ID,
    evaluate_artifact_canvas,
)


class ArtifactCanvasSqlAlchemyAdapter:
    """Live SQLAlchemy adapter backed by blengpni_artifact_canvas_v2_f47."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch10Repository(db, FEATURE_ID)

    def create_canvas(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: ArtifactCanvasRequest,
    ) -> tuple[RepoRecord, bool]:
        eval_out = evaluate_artifact_canvas(tenant_id, req)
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

    def list_canvases(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        records = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [r.to_dict() for r in records],
            'count': len(records),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def get_canvas(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def update_canvas(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: ArtifactCanvasUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        merged = ArtifactCanvasRequest(
            artifact_title=existing.payload['artifact_title'],
            sandbox_flags=req.sandbox_flags,
            zero_egress=req.zero_egress,
            connect_src_hosts=req.connect_src_hosts,
            preview_boot_ms=req.preview_boot_ms,
            simulate_degraded=req.simulate_degraded,
        )
        eval_out = evaluate_artifact_canvas(tenant_id, merged)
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

    def delete_canvas(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {
            'feature_id': FEATURE_ID,
            'deleted': True,
            'id': record_id,
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def verify_canvas(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        res = self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
        res['feature_id'] = FEATURE_ID
        return res
