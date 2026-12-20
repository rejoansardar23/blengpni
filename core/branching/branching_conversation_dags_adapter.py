"""R08-F07: Live SQLAlchemy adapter bridging Branching DAG service with BlengpniBatch2Repository."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch2_repo import BlengpniBatch2Repository
from sqlalchemy.orm import Session

from core.branching.branching_conversation_dags_schema import (
    BranchingDagRequest,
    BranchingDagUpdateRequest,
)
from core.branching.branching_conversation_dags_service import (
    FEATURE_ID,
    evaluate_branching_dag,
)


class BranchingDagSqlAlchemyAdapter:
    """Production SQLAlchemy persistence adapter (zero in-memory state)."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch2Repository(db, FEATURE_ID)

    def create_dag(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: BranchingDagRequest,
    ) -> tuple[RepoRecord, bool]:
        payload = req.model_dump()
        result, degraded, latency_ms = evaluate_branching_dag(
            tenant_id=tenant_id,
            req=req,
            conversation_id=req.conversation_id,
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
            units_consumed=max(1, len(req.nodes)),
        )

    def get_dag(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def list_dags(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        items = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [i.to_dict() for i in items],
            'count': len(items),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def update_dag(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: BranchingDagUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        conversation_id = str(existing.payload.get('conversation_id', 'default-conversation'))
        result, degraded, latency_ms = evaluate_branching_dag(
            tenant_id=tenant_id,
            req=req,
            conversation_id=conversation_id,
        )
        merged_payload = {
            **existing.payload,
            'nodes': [n.model_dump() for n in req.nodes],
            'edges': [e.model_dump() for e in req.edges],
            'retry_attempt': req.retry_attempt,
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

    def delete_dag(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {'deleted': True, 'id': record_id, 'feature_id': FEATURE_ID}

    def verify_dag(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        return self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
