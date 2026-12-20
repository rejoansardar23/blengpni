"""R08-F55: Live SQLAlchemy adapter for Regional Data-Residency Workspace Pinning."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch11_repo import BlengpniBatch11Repository
from sqlalchemy.orm import Session

from enterprise.residency.regional_data_residency_pinning_schema import (
    RegionalResidencyRequest,
    RegionalResidencyUpdateRequest,
)
from enterprise.residency.regional_data_residency_pinning_service import (
    FEATURE_ID,
    evaluate_regional_residency_pin,
)


class RegionalResidencySqlAlchemyAdapter:
    """Live SQLAlchemy adapter backed by BlengpniBatch11Repository for R08-F55."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch11Repository(db, FEATURE_ID)

    def create_pin(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: RegionalResidencyRequest,
    ) -> tuple[RepoRecord, bool]:
        eval_out = evaluate_regional_residency_pin(tenant_id, req)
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

    def list_pins(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        records = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [r.to_dict() for r in records],
            'count': len(records),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def get_pin(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def update_pin(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: RegionalResidencyUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        merged = RegionalResidencyRequest(
            workspace_slug=existing.payload['workspace_slug'],
            pinned_region=req.pinned_region,
            target_shard_region=req.target_shard_region,
            compliance_regime=req.compliance_regime,
            simulate_degraded=req.simulate_degraded,
        )
        eval_out = evaluate_regional_residency_pin(tenant_id, merged)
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

    def delete_pin(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {
            'feature_id': FEATURE_ID,
            'deleted': True,
            'id': record_id,
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def verify_pin(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        res = self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
        res['feature_id'] = FEATURE_ID
        return res
