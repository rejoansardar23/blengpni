"""R08-F46: Live SQLAlchemy adapter for MCP Live Trace Drawer & Payload Replay."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch10_repo import BlengpniBatch10Repository
from sqlalchemy.orm import Session

from integrations.mcp_trace.mcp_live_trace_drawer_schema import (
    McpTraceReplayRequest,
    McpTraceReplayUpdateRequest,
)
from integrations.mcp_trace.mcp_live_trace_drawer_service import (
    FEATURE_ID,
    evaluate_mcp_trace,
)


class McpTraceReplaySqlAlchemyAdapter:
    """Live SQLAlchemy adapter backed by blengpni_mcp_trace_replay_f46."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch10Repository(db, FEATURE_ID)

    def create_trace(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: McpTraceReplayRequest,
    ) -> tuple[RepoRecord, bool]:
        eval_out = evaluate_mcp_trace(tenant_id, req)
        sanitized_payload = req.model_dump()
        sanitized_payload['request_payload'] = eval_out['result']['scrubbed_payload']
        return self.repo.create_or_replay(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=sanitized_payload,
            result=eval_out['result'],
            status=eval_out['status'],
            degraded=eval_out['degraded'],
            latency_ms=eval_out['latency_ms'],
            units_consumed=1,
        )

    def list_traces(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        records = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [r.to_dict() for r in records],
            'count': len(records),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def get_trace(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def update_trace(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: McpTraceReplayUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        merged = McpTraceReplayRequest(
            traceparent=existing.payload['traceparent'],
            tool_name=existing.payload['tool_name'],
            request_payload=req.request_payload,
            payload_bytes=req.payload_bytes,
            simulate_degraded=req.simulate_degraded,
        )
        eval_out = evaluate_mcp_trace(tenant_id, merged)
        sanitized_payload = merged.model_dump()
        sanitized_payload['request_payload'] = eval_out['result']['scrubbed_payload']
        return self.repo.update_with_optimistic_lock(
            tenant_id=tenant_id,
            actor_id=actor_id,
            record_id=record_id,
            expected_version=req.expected_version,
            payload=sanitized_payload,
            result=eval_out['result'],
            status=eval_out['status'],
            degraded=eval_out['degraded'],
            latency_ms=eval_out['latency_ms'],
        )

    def delete_trace(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {
            'feature_id': FEATURE_ID,
            'deleted': True,
            'id': record_id,
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def verify_trace(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        res = self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
        res['feature_id'] = FEATURE_ID
        return res
