"""R08-F12: Live SQLAlchemy adapter for Typed MCP Server & Tool-Schema Contract."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch3_repo import BlengpniBatch3Repository
from sqlalchemy.orm import Session

from api.mcp.typed_mcp_server_tool_schema_contract_schema import (
    McpToolInvocationRequest,
    McpToolInvocationUpdateRequest,
)
from api.mcp.typed_mcp_server_tool_schema_contract_service import (
    FEATURE_ID,
    evaluate_mcp_tool_invocation,
)


def _resolve_status(degraded: bool, approval_state: str) -> str:
    if degraded:
        return 'degraded'
    if approval_state == 'pending_hitl':
        return 'pending_hitl'
    return 'completed'


class McpGatewaySqlAlchemyAdapter:
    """Production SQLAlchemy persistence adapter (zero in-memory state)."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch3Repository(db, FEATURE_ID)

    def create_invocation(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: McpToolInvocationRequest,
    ) -> tuple[RepoRecord, bool]:
        payload = req.model_dump()
        result, degraded, latency_ms = evaluate_mcp_tool_invocation(
            tenant_id=tenant_id,
            tool_name=req.tool_name,
            schema_version=req.schema_version,
            req=req,
        )
        record_status = _resolve_status(degraded, str(result['approval_state']))
        return self.repo.create_or_replay(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=payload,
            result=result,
            status=record_status,
            degraded=degraded,
            latency_ms=latency_ms,
            units_consumed=max(1, len(req.required_capabilities) + len(req.arguments)),
        )

    def get_invocation(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def list_invocations(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        items = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [i.to_dict() for i in items],
            'count': len(items),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def update_invocation(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: McpToolInvocationUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        tool_name = str(existing.payload.get('tool_name', 'mcp.tool'))
        schema_version = str(existing.payload.get('schema_version', 'v1.0'))
        result, degraded, latency_ms = evaluate_mcp_tool_invocation(
            tenant_id=tenant_id,
            tool_name=tool_name,
            schema_version=schema_version,
            req=req,
        )
        merged_payload = {
            **existing.payload,
            'required_capabilities': list(req.required_capabilities),
            'granted_capabilities': list(req.granted_capabilities),
            'arguments': dict(req.arguments),
            'requires_hitl_approval': req.requires_hitl_approval,
            'hitl_approved': req.hitl_approved,
            'simulate_degraded': req.simulate_degraded,
        }
        record_status = _resolve_status(degraded, str(result['approval_state']))
        return self.repo.update_with_optimistic_lock(
            tenant_id=tenant_id,
            actor_id=actor_id,
            record_id=record_id,
            expected_version=req.expected_version,
            payload=merged_payload,
            result=result,
            status=record_status,
            degraded=degraded,
            latency_ms=latency_ms,
        )

    def delete_invocation(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {'deleted': True, 'id': record_id, 'feature_id': FEATURE_ID}

    def verify_invocation(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        return self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
