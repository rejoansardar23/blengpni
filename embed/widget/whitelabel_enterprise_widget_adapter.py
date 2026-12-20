"""R08-F74: Live SQLAlchemy adapter for Embeddable White-Label Enterprise AI Widget."""

from __future__ import annotations

from typing import Any

from open_webui.repositories.blengpni_batch1_repo import RepoRecord
from open_webui.repositories.blengpni_batch15_repo import BlengpniBatch15Repository
from sqlalchemy.orm import Session

from embed.widget.whitelabel_enterprise_widget_schema import (
    WhitelabelWidgetRequest,
    WhitelabelWidgetUpdateRequest,
)
from embed.widget.whitelabel_enterprise_widget_service import (
    FEATURE_ID,
    evaluate_whitelabel_widget,
)


class WhitelabelWidgetSqlAlchemyAdapter:
    """Live SQLAlchemy adapter backed by blengpni_whitelabel_widget_f74."""

    def __init__(self, db: Session) -> None:
        self.repo = BlengpniBatch15Repository(db, FEATURE_ID)

    def create_widget(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        idempotency_key: str,
        req: WhitelabelWidgetRequest,
    ) -> tuple[RepoRecord, bool]:
        eval_out = evaluate_whitelabel_widget(tenant_id, req)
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

    def list_widgets(self, *, tenant_id: str, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        records = self.repo.list_by_tenant(tenant_id=tenant_id, limit=limit, offset=offset)
        return {
            'feature_id': FEATURE_ID,
            'items': [r.to_dict() for r in records],
            'count': len(records),
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def get_widget(self, *, tenant_id: str, record_id: str) -> RepoRecord:
        return self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)

    def update_widget(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        record_id: str,
        req: WhitelabelWidgetUpdateRequest,
    ) -> RepoRecord:
        existing = self.repo.get_by_id(tenant_id=tenant_id, record_id=record_id)
        merged = WhitelabelWidgetRequest(
            host_origin=existing.payload['host_origin'],
            bundle_size_kb=req.bundle_size_kb,
            shadow_dom_isolated=req.shadow_dom_isolated,
            csp_frame_ancestors_strict=req.csp_frame_ancestors_strict,
            oidc_passthrough=req.oidc_passthrough,
            simulate_degraded=req.simulate_degraded,
        )
        eval_out = evaluate_whitelabel_widget(tenant_id, merged)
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

    def delete_widget(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        self.repo.soft_delete(tenant_id=tenant_id, record_id=record_id)
        return {
            'feature_id': FEATURE_ID,
            'deleted': True,
            'id': record_id,
            'total_usage_units': self.repo.get_total_usage_units(tenant_id),
        }

    def verify_widget(self, *, tenant_id: str, record_id: str) -> dict[str, Any]:
        res = self.repo.verify_checksum(tenant_id=tenant_id, record_id=record_id)
        res['feature_id'] = FEATURE_ID
        return res
