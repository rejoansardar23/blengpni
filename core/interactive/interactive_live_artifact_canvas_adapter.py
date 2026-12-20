"""R08-F04: Live SQLAlchemy adapter bridging Artifact Canvas service with BlengpniBatch1Repository."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import BlengpniBatch1Repository, RepoRecord
from sqlalchemy.orm import Session

from core.interactive.interactive_live_artifact_canvas_schema import (
    ArtifactCanvasRequest,
    ArtifactCanvasUpdateRequest,
)
from core.interactive.interactive_live_artifact_canvas_service import (
    FEATURE_ID,
    render_artifact_canvas,
    verify_grounded_spans,
)


class ArtifactCanvasSqlAlchemyAdapter:
    """Production SQLAlchemy persistence adapter (zero in-memory state)."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch1Repository(db, FEATURE_ID)

    def create_canvas(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: ArtifactCanvasRequest,
    ) -> tuple[RepoRecord, bool]:
        payload = req.model_dump()
        result, degraded, latency_ms = render_artifact_canvas(
            tenant_id=tenant_id,
            req=req,
            artifact_type=req.artifact_type,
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
            units_consumed=max(1, len(req.extraction_schema)),
        )

    def get_canvas(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def list_canvases(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        items = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [i.to_dict() for i in items],
            'count': len(items),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def update_canvas(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: ArtifactCanvasUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        artifact_type = str(existing.payload.get('artifact_type', 'html'))
        result, degraded, latency_ms = render_artifact_canvas(
            tenant_id=tenant_id,
            req=req,
            artifact_type=artifact_type,
        )
        merged_payload = {
            **existing.payload,
            'title': req.title,
            'source_document': req.source_document,
            'extraction_schema': req.extraction_schema,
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

    def delete_canvas(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {'deleted': True, 'id': record_id, 'feature_id': FEATURE_ID}

    def verify_canvas(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        checksum_res = self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
        record = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        source_document = str(record.payload.get('source_document', ''))
        spans = record.result.get('grounded_spans', [])
        spans_valid = verify_grounded_spans(source_document, spans)
        return {
            **checksum_res,
            'valid': bool(checksum_res['valid']) and spans_valid,
            'spans_valid': spans_valid,
            'span_count': len(spans) if isinstance(spans, list) else 0,
        }
