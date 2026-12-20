"""R08-F45: Live SQLAlchemy adapter for Inline MCP Tool-Call Approval & Arg-Edit Cards."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch9_repo import BlengpniBatch9Repository
from sqlalchemy.orm import Session

from ux.hitl.inline_mcp_tool_call_approval_schema import (
    McpToolApprovalRequest,
    McpToolApprovalUpdateRequest,
)
from ux.hitl.inline_mcp_tool_call_approval_service import (
    FEATURE_ID,
    evaluate_mcp_tool_approval,
)


class McpHitlApprovalSqlAlchemyAdapter:
    """Live SQLAlchemy adapter backed by BlengpniBatch9Repository for R08-F45."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch9Repository(db, FEATURE_ID)

    def create_approval(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: McpToolApprovalRequest,
    ) -> tuple[RepoRecord, bool]:
        eval_out = evaluate_mcp_tool_approval(tenant_id, req)
        return self.repo.create_or_replay(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=req.model_dump(),
            result=eval_out['result'],
            status=eval_out['status'],
            degraded=eval_out['degraded'],
            latency_ms=eval_out['latency_ms'],
            units_consumed=max(1, len(eval_out['result']['edited_keys'])),
        )

    def list_approvals(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        records = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [r.to_dict() for r in records],
            'count': len(records),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def get_approval(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def update_approval(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: McpToolApprovalUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        merged = McpToolApprovalRequest(
            tool_name=existing.payload['tool_name'],
            is_write_tool=existing.payload.get('is_write_tool', True),
            original_args=existing.payload['original_args'],
            edited_args=req.edited_args,
            decision=req.decision,
            policy_auto_allow_id=req.policy_auto_allow_id,
            simulate_degraded=req.simulate_degraded,
        )
        eval_out = evaluate_mcp_tool_approval(tenant_id, merged)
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

    def delete_approval(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {
            'feature_id': FEATURE_ID,
            'deleted': True,
            'id': record_id,
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def verify_approval(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        res = self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
        res['feature_id'] = FEATURE_ID
        return res
