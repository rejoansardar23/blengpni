"""R08-F57: Live SQLAlchemy adapter for Scoped Project Memory Capsules."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch12_repo import BlengpniBatch12Repository
from sqlalchemy.orm import Session

from memory.capsules.scoped_project_memory_capsules_schema import (
    MemoryCapsuleRequest,
    MemoryCapsuleUpdateRequest,
)
from memory.capsules.scoped_project_memory_capsules_service import (
    FEATURE_ID,
    evaluate_memory_capsule,
)


class MemoryCapsuleSqlAlchemyAdapter:
    """Live SQLAlchemy adapter backed by blengpni_memory_capsule_f57."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch12Repository(db, FEATURE_ID)

    def create_capsule(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: MemoryCapsuleRequest,
    ) -> tuple[RepoRecord, bool]:
        eval_out = evaluate_memory_capsule(tenant_id, req)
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

    def list_capsules(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        records = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [r.to_dict() for r in records],
            'count': len(records),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def get_capsule(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def update_capsule(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: MemoryCapsuleUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        merged = MemoryCapsuleRequest(
            project_slug=existing.payload['project_slug'],
            token_budget=req.token_budget,
            acl_bound=req.acl_bound,
            facts=req.facts,
            simulate_degraded=req.simulate_degraded,
        )
        eval_out = evaluate_memory_capsule(tenant_id, merged)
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

    def delete_capsule(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {
            'feature_id': FEATURE_ID,
            'deleted': True,
            'id': record_id,
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def verify_capsule(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        res = self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
        res['feature_id'] = FEATURE_ID
        return res
