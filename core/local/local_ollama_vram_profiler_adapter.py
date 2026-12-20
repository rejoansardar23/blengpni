"""R08-F05: Live SQLAlchemy adapter for Local Ollama VRAM Profiler."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import BlengpniBatch1Repository, RepoRecord
from sqlalchemy.orm import Session

from core.local.local_ollama_vram_profiler_schema import (
    VramProfilerRequest,
    VramProfilerUpdateRequest,
)
from core.local.local_ollama_vram_profiler_service import (
    FEATURE_ID,
    evaluate_vram_profile,
)


class VramProfilerSqlAlchemyAdapter:
    """Production SQLAlchemy persistence adapter (zero in-memory state)."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch1Repository(db, FEATURE_ID)

    def create_profile(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: VramProfilerRequest,
    ) -> tuple[RepoRecord, bool]:
        payload = req.model_dump()
        result, degraded, latency_ms = evaluate_vram_profile(
            tenant_id=tenant_id,
            model_name=req.model_name,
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

    def get_profile(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def list_profiles(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        items = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [i.to_dict() for i in items],
            'count': len(items),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def update_profile(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: VramProfilerUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        model_name = str(existing.payload.get('model_name', 'llama3:8b'))
        result, degraded, latency_ms = evaluate_vram_profile(
            tenant_id=tenant_id,
            model_name=model_name,
            req=req,
        )
        merged_payload = {
            **existing.payload,
            'quantization': req.quantization,
            'context_length': req.context_length,
            'available_vram_gb': req.available_vram_gb,
            'policy_nodes': req.policy_nodes,
            'policy_edges': [e.model_dump() for e in req.policy_edges],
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

    def delete_profile(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {'deleted': True, 'id': record_id, 'feature_id': FEATURE_ID}

    def verify_profile(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        return self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
