"""R08-F32: Live SQLAlchemy adapter for Sandboxed Plugin & Marketplace Hook Runtime."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch7_repo import BlengpniBatch7Repository
from sqlalchemy.orm import Session

from plugins.runtime.sandboxed_plugin_marketplace_hook_runtime_schema import (
    PluginRuntimeRequest,
    PluginRuntimeUpdateRequest,
)
from plugins.runtime.sandboxed_plugin_marketplace_hook_runtime_service import (
    FEATURE_ID,
    evaluate_plugin_runtime,
)


class PluginRuntimeSqlAlchemyAdapter:
    """Live SQLAlchemy adapter backed by blengpni_installed_extensions_f32."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch7Repository(db, FEATURE_ID)

    def create_extension(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: PluginRuntimeRequest,
    ) -> tuple[RepoRecord, bool]:
        eval_out = evaluate_plugin_runtime(tenant_id, req)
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

    def list_extensions(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        records = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [r.to_dict() for r in records],
            'count': len(records),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def get_extension(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def update_extension(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: PluginRuntimeUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        merged = PluginRuntimeRequest(
            plugin_id=existing.payload['plugin_id'],
            hook_event=existing.payload['hook_event'],
            requested_capabilities=req.requested_capabilities,
            memory_limit_mb=req.memory_limit_mb,
            simulate_degraded=req.simulate_degraded,
        )
        eval_out = evaluate_plugin_runtime(tenant_id, merged)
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

    def delete_extension(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {
            'feature_id': FEATURE_ID,
            'deleted': True,
            'id': record_id,
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def verify_extension(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        res = self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
        res['feature_id'] = FEATURE_ID
        return res
