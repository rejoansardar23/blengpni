"""R08-F44: Live SQLAlchemy adapter for Zero-Code MCP Server Catalog & OAuth Broker UI."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch9_repo import BlengpniBatch9Repository
from sqlalchemy.orm import Session

from integrations.mcp_catalog.zero_code_mcp_oauth_broker_schema import (
    McpOAuthBrokerRequest,
    McpOAuthBrokerUpdateRequest,
)
from integrations.mcp_catalog.zero_code_mcp_oauth_broker_service import (
    FEATURE_ID,
    evaluate_mcp_oauth_broker,
)


def _redacted_payload(req: McpOAuthBrokerRequest, eval_out: dict[str, Any]) -> dict[str, Any]:
    payload = req.model_dump()
    payload['oauth_access_token'] = f'sha256:{eval_out["result"]["token_sha256"]}'
    return payload


class McpOAuthBrokerSqlAlchemyAdapter:
    """Live SQLAlchemy adapter backed by Batch 9 repository for R08-F44."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch9Repository(db, FEATURE_ID)

    def create_connection(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: McpOAuthBrokerRequest,
    ) -> tuple[RepoRecord, bool]:
        eval_out = evaluate_mcp_oauth_broker(tenant_id, req)
        return self.repo.create_or_replay(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=_redacted_payload(req, eval_out),
            result=eval_out['result'],
            status=eval_out['status'],
            degraded=eval_out['degraded'],
            latency_ms=eval_out['latency_ms'],
            units_consumed=max(1, len(eval_out['result']['scopes'])),
        )

    def list_connections(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        records = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [r.to_dict() for r in records],
            'count': len(records),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def get_connection(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def update_connection(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: McpOAuthBrokerUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        merged = McpOAuthBrokerRequest(
            server_slug=existing.payload['server_slug'],
            oauth_provider=existing.payload['oauth_provider'],
            scopes=req.scopes,
            oauth_access_token=req.oauth_access_token,
            connect_duration_seconds=req.connect_duration_seconds,
            simulate_degraded=req.simulate_degraded,
        )
        eval_out = evaluate_mcp_oauth_broker(tenant_id, merged)
        return self.repo.update_with_optimistic_lock(
            tenant_id=tenant_id,
            actor_id=actor_id,
            record_id=record_id,
            expected_version=req.expected_version,
            payload=_redacted_payload(merged, eval_out),
            result=eval_out['result'],
            status=eval_out['status'],
            degraded=eval_out['degraded'],
            latency_ms=eval_out['latency_ms'],
        )

    def delete_connection(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {
            'feature_id': FEATURE_ID,
            'deleted': True,
            'id': record_id,
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def verify_connection(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        res = self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
        res['feature_id'] = FEATURE_ID
        return res
