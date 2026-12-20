"""R08-F08: Live SQLAlchemy adapter for Air-Gapped Sovereign AI Bundle."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch2_repo import BlengpniBatch2Repository
from sqlalchemy.orm import Session

from core.air_gapped.air_gapped_sovereign_ai_bundle_schema import (
    SovereignBundleRequest,
    SovereignBundleUpdateRequest,
)
from core.air_gapped.air_gapped_sovereign_ai_bundle_service import (
    FEATURE_ID,
    evaluate_sovereign_bundle,
)


class SovereignBundleSqlAlchemyAdapter:
    """Production SQLAlchemy persistence adapter (zero in-memory state)."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch2Repository(db, FEATURE_ID)

    def create_bundle(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: SovereignBundleRequest,
    ) -> tuple[RepoRecord, bool]:
        payload = req.model_dump()
        result, degraded, latency_ms = evaluate_sovereign_bundle(
            tenant_id=tenant_id,
            bundle_name=req.bundle_name,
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
            units_consumed=1,
        )

    def get_bundle(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def list_bundles(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        items = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [i.to_dict() for i in items],
            'count': len(items),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def update_bundle(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: SovereignBundleUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        bundle_name = str(existing.payload.get('bundle_name', 'sovereign-default'))
        result, degraded, latency_ms = evaluate_sovereign_bundle(
            tenant_id=tenant_id,
            bundle_name=bundle_name,
            req=req,
        )
        merged_payload = {
            **existing.payload,
            'abi_version': req.abi_version,
            'cpu_quota_millicores': req.cpu_quota_millicores,
            'memory_quota_mb': req.memory_quota_mb,
            'capabilities': req.capabilities,
            'egress_allowed': req.egress_allowed,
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

    def delete_bundle(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {'deleted': True, 'id': record_id, 'feature_id': FEATURE_ID}

    def verify_bundle(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        return self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
