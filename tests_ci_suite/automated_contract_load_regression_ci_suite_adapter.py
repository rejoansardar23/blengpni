"""R08-F15: Live SQLAlchemy adapter for Automated Contract, Load & Regression CI Suite."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch3_repo import BlengpniBatch3Repository
from sqlalchemy.orm import Session

from tests_ci_suite.automated_contract_load_regression_ci_suite_schema import (
    CiQualitySnapshotRequest,
    CiQualitySnapshotUpdateRequest,
)
from tests_ci_suite.automated_contract_load_regression_ci_suite_service import (
    FEATURE_ID,
    evaluate_ci_snapshot,
)


class CiSuiteSqlAlchemyAdapter:
    """Production SQLAlchemy persistence adapter (zero in-memory state)."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch3Repository(db, FEATURE_ID)

    def create_snapshot(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: CiQualitySnapshotRequest,
    ) -> tuple[RepoRecord, bool]:
        payload = req.model_dump()
        result, degraded, latency_ms = evaluate_ci_snapshot(tenant_id=tenant_id, pipeline_id=req.pipeline_id, req=req)
        return self.repo.create_or_replay(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=payload,
            result=result,
            status='degraded' if degraded else 'completed',
            degraded=degraded,
            latency_ms=latency_ms,
            units_consumed=max(1, len(req.checks)),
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
        req: CiQualitySnapshotUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        pipeline_id = str(existing.payload.get('pipeline_id', 'pipeline'))
        result, degraded, latency_ms = evaluate_ci_snapshot(tenant_id=tenant_id, pipeline_id=pipeline_id, req=req)
        merged = {
            **existing.payload,
            'runtime_minutes': req.runtime_minutes,
            'checks': [c.model_dump() for c in req.checks],
            'simulate_degraded': req.simulate_degraded,
        }
        return self.repo.update_with_optimistic_lock(
            tenant_id=tenant_id,
            actor_id=actor_id,
            record_id=record_id,
            expected_version=req.expected_version,
            payload=merged,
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
