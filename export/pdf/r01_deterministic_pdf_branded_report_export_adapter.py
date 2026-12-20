"""R08-F24: Live SQLAlchemy adapter for R01 Deterministic PDF & Branded Report Export."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch5_repo import BlengpniBatch5Repository
from sqlalchemy.orm import Session

from export.pdf.r01_deterministic_pdf_branded_report_export_schema import (
    PdfExportRequest,
    PdfExportUpdateRequest,
)
from export.pdf.r01_deterministic_pdf_branded_report_export_service import (
    FEATURE_ID,
    render_pdf_export,
)


class PdfExportSqlAlchemyAdapter:
    """Production SQLAlchemy persistence adapter (zero in-memory state)."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch5Repository(db, FEATURE_ID)

    def create_export(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: PdfExportRequest,
    ) -> tuple[RepoRecord, bool]:
        payload = req.model_dump()
        result, degraded, latency_ms = render_pdf_export(
            tenant_id=tenant_id,
            document_title=req.document_title,
            pdf_profile=req.pdf_profile,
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
            units_consumed=max(1, len(req.sections)),
        )

    def get_export(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def list_exports(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        items = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [i.to_dict() for i in items],
            'count': len(items),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def update_export(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: PdfExportUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        document_title = str(existing.payload.get('document_title', 'Untitled Report'))
        pdf_profile = str(existing.payload.get('pdf_profile', 'PDF/A-2b'))
        result, degraded, latency_ms = render_pdf_export(
            tenant_id=tenant_id,
            document_title=document_title,
            pdf_profile=pdf_profile,
            req=req,
        )
        merged_payload = {
            **existing.payload,
            'brand_name': req.brand_name,
            'sections': [s.model_dump() for s in req.sections],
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

    def delete_export(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {'deleted': True, 'id': record_id, 'feature_id': FEATURE_ID}

    def verify_export(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        return self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
