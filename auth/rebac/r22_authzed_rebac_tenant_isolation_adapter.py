"""R08-F09: Live SQLAlchemy adapter bridging ReBAC isolation service with BlengpniBatch2Repository."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch2_repo import BlengpniBatch2Repository
from sqlalchemy.orm import Session

from auth.rebac.r22_authzed_rebac_tenant_isolation_schema import (
    RebacCheckRequest,
    RebacCheckUpdateRequest,
)
from auth.rebac.r22_authzed_rebac_tenant_isolation_service import (
    FEATURE_ID,
    evaluate_rebac_check,
)


class RebacIsolationSqlAlchemyAdapter:
    """Production SQLAlchemy persistence adapter (zero in-memory state)."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch2Repository(db, FEATURE_ID)

    def create_check(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: RebacCheckRequest,
    ) -> tuple[RepoRecord, bool]:
        payload = req.model_dump()
        result, degraded, latency_ms = evaluate_rebac_check(
            tenant_id=tenant_id,
            req=req,
            subject_id=req.subject_id,
            resource_type=req.resource_type,
            resource_id=req.resource_id,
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
            units_consumed=max(1, len(req.tuples)),
        )

    def get_check(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def list_checks(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        items = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [i.to_dict() for i in items],
            'count': len(items),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def update_check(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: RebacCheckUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        subject_id = str(existing.payload.get('subject_id', 'unknown-subject'))
        resource_type = str(existing.payload.get('resource_type', 'resource'))
        resource_id = str(existing.payload.get('resource_id', 'unknown-resource'))
        result, degraded, latency_ms = evaluate_rebac_check(
            tenant_id=tenant_id,
            req=req,
            subject_id=subject_id,
            resource_type=resource_type,
            resource_id=resource_id,
        )
        merged_payload = {
            **existing.payload,
            'permission': req.permission,
            'tuples': [t.model_dump() for t in req.tuples],
            'zed_token': req.zed_token,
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

    def delete_check(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {'deleted': True, 'id': record_id, 'feature_id': FEATURE_ID}

    def verify_check(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        return self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
