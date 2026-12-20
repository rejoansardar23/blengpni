"""R08-F06: Live SQLAlchemy adapter for Unified MCP Tool Consent UI."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch2_repo import BlengpniBatch2Repository
from sqlalchemy.orm import Session

from core.unified.unified_mcp_tool_consent_ui_schema import (
    McpConsentQueryRequest,
    McpConsentQueryUpdateRequest,
)
from core.unified.unified_mcp_tool_consent_ui_service import (
    FEATURE_ID,
    evaluate_mcp_consent_plan,
)


class McpConsentSqlAlchemyAdapter:
    """Production SQLAlchemy persistence adapter (zero in-memory state)."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch2Repository(db, FEATURE_ID)

    def create_plan(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: McpConsentQueryRequest,
    ) -> tuple[RepoRecord, bool]:
        payload = req.model_dump()
        result, degraded, latency_ms = evaluate_mcp_consent_plan(
            tenant_id=tenant_id,
            query_text=req.query_text,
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
            units_consumed=max(1, len(req.candidates)),
        )

    def get_plan(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def list_plans(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        items = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [i.to_dict() for i in items],
            'count': len(items),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def update_plan(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: McpConsentQueryUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        query_text = str(existing.payload.get('query_text', 'mcp-tool-query'))
        result, degraded, latency_ms = evaluate_mcp_consent_plan(
            tenant_id=tenant_id,
            query_text=query_text,
            req=req,
        )
        merged_payload = {
            **existing.payload,
            'principal_role': req.principal_role,
            'max_risk_tier': req.max_risk_tier,
            'candidates': [c.model_dump() for c in req.candidates],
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

    def delete_plan(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {'deleted': True, 'id': record_id, 'feature_id': FEATURE_ID}

    def verify_plan(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        return self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
