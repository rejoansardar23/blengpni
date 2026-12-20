"""R08-F38: Live SQLAlchemy adapter for Standalone Web Application."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch8_repo import BlengpniBatch8Repository
from sqlalchemy.orm import Session

from apps.web.standalone_web_app_schema import (
    WebWorkspaceBootstrapRequest,
    WebWorkspaceBootstrapUpdateRequest,
)
from apps.web.standalone_web_app_service import (
    FEATURE_ID,
    evaluate_web_workspace_session,
)


class WebWorkspaceSqlAlchemyAdapter:
    """Live SQLAlchemy adapter backed by blengpni_web_workspace_sessions_f38."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch8Repository(db, FEATURE_ID)

    def create_session(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: WebWorkspaceBootstrapRequest,
    ) -> tuple[RepoRecord, bool]:
        eval_out = evaluate_web_workspace_session(tenant_id, req)
        return self.repo.create_or_replay(
            tenant_id=tenant_id,
            actor_id=actor_id,
            idempotency_key=idempotency_key,
            payload=req.model_dump(),
            result=eval_out['result'],
            status=eval_out['status'],
            degraded=eval_out['degraded'],
            latency_ms=eval_out['latency_ms'],
            units_consumed=max(1, len(req.enabled_routes)),
        )

    def list_sessions(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        records = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [r.to_dict() for r in records],
            'count': len(records),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def get_session(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def update_session(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: WebWorkspaceBootstrapUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        merged = WebWorkspaceBootstrapRequest(
            workspace_slug=existing.payload['workspace_slug'],
            enabled_routes=req.enabled_routes,
            wcag_contrast_ratio=req.wcag_contrast_ratio,
            enforce_wcag_aa=req.enforce_wcag_aa,
            standalone_independent=req.standalone_independent,
            simulate_degraded=req.simulate_degraded,
        )
        eval_out = evaluate_web_workspace_session(tenant_id, merged)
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

    def delete_session(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {
            'feature_id': FEATURE_ID,
            'deleted': True,
            'id': record_id,
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def verify_session(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        res = self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
        res['feature_id'] = FEATURE_ID
        return res
