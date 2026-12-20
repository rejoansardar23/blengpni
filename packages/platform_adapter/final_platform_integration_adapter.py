"""R08-F40: Live SQLAlchemy adapter for Final Platform Integration (P3 Kestrel Agentic OS)."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch8_repo import BlengpniBatch8Repository
from sqlalchemy.orm import Session

from packages.platform_adapter.final_platform_integration_schema import (
    PlatformBindingRequest,
    PlatformBindingUpdateRequest,
)
from packages.platform_adapter.final_platform_integration_service import (
    FEATURE_ID,
    evaluate_platform_binding,
)


class PlatformIntegrationSqlAlchemyAdapter:
    """Live SQLAlchemy adapter backed by BlengpniBatch8Repository for R08-F40."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch8Repository(db, FEATURE_ID)

    def create_binding(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: PlatformBindingRequest,
    ) -> tuple[RepoRecord, bool]:
        eval_out = evaluate_platform_binding(tenant_id, req)
        return self.repo.create_or_replay(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=req.model_dump(),
            result=eval_out['result'],
            status=eval_out['status'],
            degraded=eval_out['degraded'],
            latency_ms=eval_out['latency_ms'],
            units_consumed=max(1, len(req.participating_repos)),
        )

    def list_bindings(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        records = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [r.to_dict() for r in records],
            'count': len(records),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def get_binding(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def update_binding(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: PlatformBindingUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        merged = PlatformBindingRequest(
            platform_id=existing.payload['platform_id'],
            sdk_contract=existing.payload['sdk_contract'],
            participating_repos=req.participating_repos,
            standalone_guarantee=req.standalone_guarantee,
            simulate_degraded=req.simulate_degraded,
        )
        eval_out = evaluate_platform_binding(tenant_id, merged)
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

    def delete_binding(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {
            'feature_id': FEATURE_ID,
            'deleted': True,
            'id': record_id,
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def verify_binding(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        res = self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
        res['feature_id'] = FEATURE_ID
        return res
