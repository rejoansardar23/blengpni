"""R08-F56: Live SQLAlchemy adapter for Transparent Personal & Team Memory Ledger UI."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch12_repo import BlengpniBatch12Repository
from sqlalchemy.orm import Session

from memory.ledger.transparent_memory_ledger_schema import (
    MemoryLedgerRequest,
    MemoryLedgerUpdateRequest,
)
from memory.ledger.transparent_memory_ledger_service import (
    FEATURE_ID,
    evaluate_memory_ledger,
)


class MemoryLedgerSqlAlchemyAdapter:
    """Live SQLAlchemy adapter backed by blengpni_memory_ledger_f56."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch12Repository(db, FEATURE_ID)

    def create_entry(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: MemoryLedgerRequest,
    ) -> tuple[RepoRecord, bool]:
        eval_out = evaluate_memory_ledger(tenant_id, req)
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

    def list_entries(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        records = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [r.to_dict() for r in records],
            'count': len(records),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def get_entry(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def update_entry(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: MemoryLedgerUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        merged = MemoryLedgerRequest(
            scope=existing.payload['scope'],
            memory_key=existing.payload['memory_key'],
            memory_value=req.memory_value,
            base_confidence=req.base_confidence,
            age_days=req.age_days,
            ttl_days=req.ttl_days,
            owner_role_approved=req.owner_role_approved,
            simulate_degraded=req.simulate_degraded,
        )
        eval_out = evaluate_memory_ledger(tenant_id, merged)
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

    def delete_entry(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {
            'feature_id': FEATURE_ID,
            'deleted': True,
            'id': record_id,
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def verify_entry(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        res = self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
        res['feature_id'] = FEATURE_ID
        return res
