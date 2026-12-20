"""R08-F14: Live SQLAlchemy adapter for R24 Hybrid Lexical-Vector Search Adapter."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch3_repo import BlengpniBatch3Repository
from sqlalchemy.orm import Session

from search.meili.r24_hybrid_lexical_vector_search_adapter_schema import (
    HybridSearchRequest,
    HybridSearchUpdateRequest,
)
from search.meili.r24_hybrid_lexical_vector_search_adapter_service import (
    FEATURE_ID,
    evaluate_hybrid_search,
)


class HybridSearchSqlAlchemyAdapter:
    """Production SQLAlchemy persistence adapter (zero in-memory state)."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch3Repository(db, FEATURE_ID)

    def create_checkpoint(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: HybridSearchRequest,
    ) -> tuple[RepoRecord, bool]:
        payload = req.model_dump()
        result, degraded, latency_ms = evaluate_hybrid_search(
            tenant_id=tenant_id,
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
            units_consumed=max(1, len(req.documents)),
        )

    def get_checkpoint(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def list_checkpoints(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        items = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [i.to_dict() for i in items],
            'count': len(items),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def update_checkpoint(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: HybridSearchUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        result, degraded, latency_ms = evaluate_hybrid_search(
            tenant_id=tenant_id,
            req=req,
        )
        merged_payload = {
            **existing.payload,
            'query_text': req.query_text,
            'query_embedding': list(req.query_embedding),
            'documents': [d.model_dump() for d in req.documents],
            'rrf_k': req.rrf_k,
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

    def delete_checkpoint(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {'deleted': True, 'id': record_id, 'feature_id': FEATURE_ID}

    def verify_checkpoint(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        return self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
