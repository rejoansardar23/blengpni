"""R08-F10: Live SQLAlchemy adapter for R38 Unified AI Router & DLP Guardrails."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch2_repo import BlengpniBatch2Repository
from sqlalchemy.orm import Session

from ai.router.r38_unified_ai_router_dlp_guardrails_schema import (
    AiRouterDlpRequest,
    AiRouterDlpUpdateRequest,
)
from ai.router.r38_unified_ai_router_dlp_guardrails_service import (
    FEATURE_ID,
    route_and_redact,
)


class AiRouterSqlAlchemyAdapter:
    """Production SQLAlchemy persistence adapter (zero in-memory state)."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch2Repository(db, FEATURE_ID)

    def create_trace(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: AiRouterDlpRequest,
    ) -> tuple[RepoRecord, bool]:
        payload = req.model_dump()
        result, degraded, latency_ms = route_and_redact(tenant_id=tenant_id, req=req)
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

    def get_trace(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def list_traces(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        items = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [i.to_dict() for i in items],
            'count': len(items),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def update_trace(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: AiRouterDlpUpdateRequest,
    ) -> RepoRecord:
        result, degraded, latency_ms = route_and_redact(tenant_id=tenant_id, req=req)
        merged_payload = req.model_dump()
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

    def delete_trace(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {'deleted': True, 'id': record_id, 'feature_id': FEATURE_ID}

    def verify_trace(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        return self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
