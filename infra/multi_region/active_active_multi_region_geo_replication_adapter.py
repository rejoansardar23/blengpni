"""R08-F36: Live SQLAlchemy adapter for Active-Active Multi-Region Geo-Replication."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch8_repo import BlengpniBatch8Repository
from sqlalchemy.orm import Session

from infra.multi_region.active_active_multi_region_geo_replication_schema import (
    GeoReplicationRequest,
    GeoReplicationUpdateRequest,
)
from infra.multi_region.active_active_multi_region_geo_replication_service import (
    FEATURE_ID,
    evaluate_geo_replication,
)


class GeoReplicationSqlAlchemyAdapter:
    """Live SQLAlchemy adapter backed by blengpni_regional_shard_directory_f36."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch8Repository(db, FEATURE_ID)

    def create_shard(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: GeoReplicationRequest,
    ) -> tuple[RepoRecord, bool]:
        eval_out = evaluate_geo_replication(tenant_id, req)
        return self.repo.create_or_replay(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=req.model_dump(),
            result=eval_out['result'],
            status=eval_out['status'],
            degraded=eval_out['degraded'],
            latency_ms=eval_out['latency_ms'],
            units_consumed=max(1, len(req.replica_regions)),
        )

    def list_shards(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        records = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [r.to_dict() for r in records],
            'count': len(records),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def get_shard(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def update_shard(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: GeoReplicationUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        merged = GeoReplicationRequest(
            home_region=existing.payload['home_region'],
            replica_regions=req.replica_regions,
            residency_locked=req.residency_locked,
            edge_ttfb_ms=req.edge_ttfb_ms,
            simulate_degraded=req.simulate_degraded,
        )
        eval_out = evaluate_geo_replication(tenant_id, merged)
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

    def delete_shard(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {
            'feature_id': FEATURE_ID,
            'deleted': True,
            'id': record_id,
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def verify_shard(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        res = self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
        res['feature_id'] = FEATURE_ID
        return res
