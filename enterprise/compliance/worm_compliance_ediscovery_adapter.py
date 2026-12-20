"""R08-F53: Live SQLAlchemy adapter for Immutable WORM Compliance Archive & eDiscovery UI."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch11_repo import BlengpniBatch11Repository
from sqlalchemy.orm import Session

from enterprise.compliance.worm_compliance_ediscovery_schema import (
    WormArchiveRequest,
    WormArchiveUpdateRequest,
)
from enterprise.compliance.worm_compliance_ediscovery_service import (
    FEATURE_ID,
    evaluate_worm_archive,
)


class WormArchiveSqlAlchemyAdapter:
    """Live SQLAlchemy adapter backed by BlengpniBatch11Repository for R08-F53."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch11Repository(db, FEATURE_ID)

    def create_archive(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: WormArchiveRequest,
    ) -> tuple[RepoRecord, bool]:
        eval_out = evaluate_worm_archive(tenant_id, req)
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

    def list_archives(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        records = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [r.to_dict() for r in records],
            'count': len(records),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def get_archive(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def update_archive(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: WormArchiveUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        merged = WormArchiveRequest(
            case_id=existing.payload['case_id'],
            custodian_emails=existing.payload['custodian_emails'],
            legal_hold_active=req.legal_hold_active,
            retention_days=req.retention_days,
            export_latency_ms=req.export_latency_ms,
            simulate_degraded=req.simulate_degraded,
        )
        eval_out = evaluate_worm_archive(tenant_id, merged)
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

    def delete_archive(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {
            'feature_id': FEATURE_ID,
            'deleted': True,
            'id': record_id,
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def verify_archive(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        res = self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
        res['feature_id'] = FEATURE_ID
        return res
