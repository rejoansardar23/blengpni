"""R08-F17: Live SQLAlchemy adapter for Postgres/Object-Store Partitioning & Backup."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch4_repo import BlengpniBatch4Repository
from sqlalchemy.orm import Session

from db.storage.postgres_object_store_partitioning_backup_schema import (
    PartitionPlanRequest,
    PartitionPlanUpdateRequest,
)
from db.storage.postgres_object_store_partitioning_backup_service import (
    FEATURE_ID,
    evaluate_partition_plan,
)


class StoragePartitionSqlAlchemyAdapter:
    """Production SQLAlchemy persistence adapter (zero in-memory state)."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch4Repository(db, FEATURE_ID)

    def create_plan(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: PartitionPlanRequest,
    ) -> tuple[RepoRecord, bool]:
        payload = req.model_dump()
        result, degraded, latency_ms = evaluate_partition_plan(
            tenant_id=tenant_id,
            table_family=req.table_family,
            time_bucket=req.time_bucket,
            partition_count=req.partition_count,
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
            units_consumed=max(1, req.partition_count),
        )

    def get_plan(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def list_plans(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        items = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [i.to_dict() for i in items],
            'count': len(items),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def update_plan(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: PartitionPlanUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        table_family = str(existing.payload.get('table_family', 'default_table'))
        time_bucket = str(existing.payload.get('time_bucket', '2026_01'))
        partition_count = int(existing.payload.get('partition_count', 16))
        result, degraded, latency_ms = evaluate_partition_plan(
            tenant_id=tenant_id,
            table_family=table_family,
            time_bucket=time_bucket,
            partition_count=partition_count,
            req=req,
        )
        merged = {
            **existing.payload,
            'retention_days': req.retention_days,
            'pitr_enabled': req.pitr_enabled,
            'estimated_p95_read_ms': req.estimated_p95_read_ms,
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

    def delete_plan(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {'deleted': True, 'id': record_id, 'feature_id': FEATURE_ID}

    def verify_plan(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        return self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
